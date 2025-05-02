import os
import json
import logging
from sqlalchemy.exc import IntegrityError
import pendulum
from datetime import date, datetime, timedelta
from decimal import Decimal, ROUND_DOWN
from uuid_extensions import uuid7
from domain.entities.addendas.addendas import (
    RegistersAddendasDetails,
    RegistersAddendasHeaders,
)
from domain.entities.catalogs.business_areas import BusinessAreas
from domain.entities.catalogs.cat_taxes import CatTaxes
from domain.entities.catalogs.object_status import ObjectStatus
from domain.entities.credit.credit import CfdisRelationship
from domain.entities.invoice.electronic_postmark import ElectronicPostmark
from domain.entities.invoice.flat_fee import FlatFees
from domain.entities.invoice.invoice_externals import (
    InvoicesExternals,
    HeaderInvoicesExternal,
    DetailInvoicesExternal,
    RelationInvoicesExternal,
)
from domain.entities.invoice.not_air_sales import NotAirSaleInvoices
from domain.entities.contracts.balances_contracts import BalancesContracts
from domain.entities.filter import FilterContract
from domain.repositories.addendas.addendas import RegisterAddendasRepository
from domain.repositories.catalogs.cat_object import CatObjectRepository
from domain.repositories.catalogs.cat_tax_repository import CatTaxesRepository
from domain.repositories.customer.customers import CustomerRepository
from domain.repositories.electronic_postmark.electronic_postmark import (
    ElectronicPostmarkRepository,
)
from domain.repositories.flat_fees.flat_fee import FlatFeeRepository
from domain.repositories.invoice.invoice_repository import (
    InvoiceRepository, InvoiceFixDataRepository)
from domain.repositories.invoice.invoice_repository import FilteredInvoiceRepository
from domain.repositories.invoice.cat_invoices_outer_id import CatInvoicesOuterIdRepository
from domain.repositories.cfdis.cfdis import CFDIRepository
from domain.repositories.not_air_sales.not_air_sales import NotAirSalesRepository
from domain.repositories.Contract.contract import ContractRepository
from domain.repositories.invoice.invoice_external_repository import InvoiceExternalRepository
from domain.utils.constants import ErrorCode, Subsidiaries, CatTipoRelacionSat
from result import Ok, Err
from domain.utils.constants import TZ
from domain.utils.business_constants import Business_constants
from domain.entities.invoice.invoice_classification import InvoiceClassification
from domain.utils.data_sanitization_utils import deep_type_to_string, sanatize_data
from domain.utils.replace_to_str import replace_to_str
from domain.utils.response_message import ErrorMessage
from domain.utils.status_enums import DocumentTypes, Facturas, FlatFee, NotasDeCredito
from domain.utils.validate_json import validate_json
from domain.utils.validation_data import (
    validation_data,
    validate_cuenta_terceros,
    validate_invoice_classification,
)
from domain.utils.get_zip_code import get_zipcode
from infrastructure.session_manager import SessionManager

from domain.repositories.catalogs.cat_sansa_rates_repository import (
    CatSansaRatesRepository,
)
from domain.entities.invoice.invoices import Invoices
from domain.entities.catalogs.cat_invoicing_types import CatInvoicingTypes

from domain.entities.invoice.invoice_externals import InvoicesExternals
from domain.entities.catalogs.cat_sansa_airplanes import CatSansaAirplanes
from domain.entities.catalogs.cat_sansa_rates import CatSansaRates
from domain.entities.invoice.invoice_details import InvoiceDetails
from domain.entities.invoice.invoice_fix_data import InvoiceFixData
from domain.entities.invoice.general_public import GeneralPublic
from domain.entities.invoice.flight_plan import FlightPlan
from domain.entities.invoice.invoice_cuenta_terceros import InvoiceCuentaTerceros
from domain.entities.invoice.billing_policy_setup import PolicySetup
from application.actions.custom_action import register_action
from domain.entities.filter import (
    FilterBilling,
    FilterInvoiceForCFDIRelationship,
    FilterPolicyByClassification,
    FilterStatusByObject,
    FilterInvoicesByCompanyClientYear
)
from domain.utils.status_proxy import StatusProxy
from domain.utils.status_enums import Generico, Taxes
from domain.entities.contracts.contracts_invoice import ContractsInvoice
from domain.utils.replace_to_str import replace_none
from application.events_manager import DOMAIN_EVENTS
from domain.entities.multi_pac.xml_set import (
    Header,
    GeneralPublicData,
    Body,
    CuentaTerceros,
    FixedData,
    XmlSet,
    Retencion,
    Traslado,
    RelatedCFDI,
    AddendaValue,
    ElectronicPostmarkSend,
    ImpuestoRetencionLocal
)
from domain.repositories.credit.credit import CreditNoteRepository, CreditNoteFixedDataRepository
from domain.entities.credit.credit import CreditNote
from domain.repositories.companies.subsidiary import SubsidiariesRepository
from domain.utils.data_sanitization_utils import deep_type_to_string
from domain.utils.response_message import ErrorMessage, OkMessage
from infrastructure.no_sql_session import NoSQLSessionManager
from domain.repositories.mongo.mongo_manager import MongoManger
from domain.repositories.mongo.mongo_parce_uuid import is_valid_uuid
from datetime import datetime
from bson.binary import Binary
from domain.utils.constants import SCHEMA_BILLING
from domain.utils.rounder import round_up, to_fixed, round_up_total_sat
import uuid
from application.actions.invoice.invoice_mongo import insert_xml_into_mongo

USER_ACTIONS = "MJTH"
IS_PYTEST = "PYTEST_CURRENT_TEST" in os.environ

logger = logging.getLogger(__name__)


@register_action("billing-collect.invoice.create.in")
def invoice_created(data, context):
    result = process_invoice_data(data, context)

    if isinstance(result, Err):
        return result

    return Ok(result) 

def process_invoice_data(data, context):
    results = []
    try:
        if not validate_json(data):
            raise ValueError("JSON inválido: contiene campos vacíos o nulos")

        with SessionManager() as session_manager:
            repository = InvoiceRepository(None, session_manager)
            register_addendas_repository = RegisterAddendasRepository(session_manager)
            customer_repository = CustomerRepository(session_manager)
            electronic_postmark_repository = ElectronicPostmarkRepository(session_manager)
            subsidiary_repository = SubsidiariesRepository(Invoices, session_manager)
            invoice_outer_repository = CatInvoicesOuterIdRepository(session_manager)
            email = context["email"]

            for global_invoice in data.get("invoice", []):
                try:
                    data_invoice = Invoices(**global_invoice)
                    data_invoice_fixed = InvoiceFixData(
                        **global_invoice.get("invoice_fixed_data")
                    )
                    exchange_rate = global_invoice.get("exchange_rate")
                    general_public_info = global_invoice.get("general_public")
                    data_invoice_details = global_invoice.get("invoice_details", [])
                    data_invoice_classification = InvoiceClassification(
                        **global_invoice.get("invoice_classification")
                    )
                    data_general_public = None
                    amount_retained = 0
                    type_retained = None

                    import_retained = global_invoice.get("import_retained")
                    retained_discount = Decimal(0.0)
                    credit_days = customer_repository.get_credit_days(
                        global_invoice["invoice_fixed_data"]["customer_id"],
                        global_invoice["subsidiary_id"],
                    )
                    blocking_days = customer_repository.get_customer_blocking_date(
                        global_invoice["invoice_fixed_data"]["customer_id"],
                        global_invoice["subsidiary_id"],
                    )

                    if blocking_days[1]:
                        blocking_days = blocking_days[0] + blocking_days[2]
                    else:
                        blocking_days = blocking_days[0]

                    data_invoice.customer_id = data_invoice_fixed.customer_id
                    data_invoice.date_invoice = pendulum.now(tz=TZ).start_of("day")
                    data_invoice.date_create = pendulum.now(tz=TZ)
                    data_invoice.date_upgrade = pendulum.now(tz=TZ)
                    data_invoice.is_electronic = True
                    data_invoice.created_by = email
                    data_invoice.updated_by = email
                    data_invoice.object_status_id = Facturas.EN_TRANSITO.value
                    data_invoice.date_maturity = data_invoice.date_invoice + timedelta(
                        days=int(credit_days)
                    )
                    data_invoice.date_block_customer = (
                            data_invoice.date_invoice + timedelta(days=int(blocking_days))
                    )
                    data_invoice.receivable_class_id = Facturas.COBRABLE.value

                    discount = Decimal(0.0)
                    subtotal = Decimal(0.0)
                    retained_discount = Decimal(0.0)
                    total = Decimal(0.0)
                    iva = Decimal(0.0)
                    tasa_iva = float(global_invoice.get("tax_number", 0))
                    invoice_calculated_iva_witheld = Decimal(0.0)
                    invoice_calculated_iva_ieps = Decimal(0.0)
                    invoice_retained_fee = Decimal(0.0)
                    invoice_calculated_tax_withheld = Decimal(0.0)

                    if data_invoice_details:
                        if invoices_details_insert(
                                data_invoice_details,
                                email,
                                data_invoice.invoice_id,
                                tasa_iva,
                                exchange_rate,
                                repository,
                                register_addendas_repository,
                                session_manager
                        ):
                            for details in data_invoice_details:
                                detail_quantity = details.get("quantity")
                                detail_unit_price = details.get("unit_price")
                                detail_discount = replace_none(details.get("discount", "0"))
                                detail_calculated_local_tax = Decimal(0.0)

                                detail_tasa_iva_witheld = replace_none(details.get("iva_amount_withheld", "0"), 0)
                                detail_tasa_iva_ieps = replace_none(details.get("ieps_amount"), "0")

                                detail_subtotal = Decimal(detail_quantity) * Decimal(detail_unit_price)

                                detail_calculated_iva_witheld = Decimal(detail_tasa_iva_witheld) * Decimal(detail_subtotal)
                                detail_calculated_iva_ieps = Decimal(detail_tasa_iva_ieps) * Decimal(detail_subtotal)
                                if details.get("local_tax_factor"):
                                    invoice_retained_fee = Decimal(details.get("local_tax_fee", "0"))
                                    detail_calculated_local_tax = Decimal(detail_subtotal) * (invoice_retained_fee / 100)
                                invoice_calculated_iva_witheld += detail_calculated_iva_witheld
                                invoice_calculated_iva_ieps += detail_calculated_iva_ieps
                                invoice_calculated_tax_withheld += detail_calculated_local_tax
								

                                subtotal += Decimal(detail_subtotal)
                                discount += Decimal(round_up(detail_discount,4))

                    subtotal = float(subtotal)

                    if import_retained or invoice_calculated_tax_withheld:
                        if invoice_calculated_tax_withheld:
                            retained_discount = invoice_calculated_tax_withheld
                        else:
                            amount_retained = float(import_retained.get("amount_retained", 0))
                            type_retained = import_retained.get("type_retained", "fixed")
                            retained_discount = import_retained_calculations(amount_retained, type_retained, subtotal)

                    data_invoice.subtotal = str(round_up_total_sat(subtotal))
                    iva = round_up_total_sat((float((float(subtotal) - float(discount)) + float(invoice_calculated_iva_ieps)) * tasa_iva)) 
                    total = (((float(Decimal(iva)) + float(data_invoice.subtotal)) + float(invoice_calculated_iva_ieps)) - float(invoice_calculated_iva_witheld)) - float(retained_discount) - float(discount)
                    data_invoice.total = str(round_up_total_sat(total))
                    data_invoice.iva_amount = str(round_up_total_sat(iva))
                    data_invoice.discount = str(round_up_total_sat(Decimal(discount)))
                    data_invoice.iva_amount_withheld = str(round_up_total_sat(Decimal(invoice_calculated_iva_witheld)))
                    data_invoice.ieps_amount = str(round_up_total_sat(Decimal(invoice_calculated_iva_ieps)))
                    data_invoice.amount_retained = str(round_up_total_sat(Decimal(invoice_calculated_tax_withheld if invoice_calculated_tax_withheld else  str(round_up_total_sat(Decimal(retained_discount))))))
                    data_invoice.retained_fee = str(round_up_total_sat(Decimal(invoice_retained_fee if invoice_retained_fee else  str(round_up_total_sat(Decimal(amount_retained))))))
                    data_invoice.type_retained = type_retained
                    data_invoice.balance = str(data_invoice.total)    
                    
                    if data_invoice.cost_center == 'undefined':
                        data_invoice.cost_center = None
                    if data_invoice.discount == 'undefined':
                        data_invoice.discount = '0'
                        
                    # data_invoice.inv_object_status_id = '01905186-a604-7d83-a83e-57d97a90d9bb'

                    repository.insert(data_invoice)
                    # insert invoice into dynamodb using InvoiceExternalRepository

                    if global_invoice.get("contracts"):

                        releasable_amount = 0
                        if global_invoice.get("related_cfdis"):
                            releasable_amount = get_releasable_subtotal_invoice(global_invoice.get("related_cfdis"), 
                                                                                global_invoice.get("contracts")[0]["contract_id"], session_manager)

                        data_invoice_contracts = global_invoice.get("contracts")
                        for contracts in data_invoice_contracts:
                            contract_invoice_id = contracts.get("contract_invoice_id")
                            invoice_id = contracts.get("invoice_id")
                            contract_id = contracts.get("contract_id")
                            amount_to_bill = contracts.get("amount_to_bill")
                            percentage = contracts.get("percentage")
                            contract_total_related = contracts.get("total_amount")
                            contract_subtotal_related = amount_to_bill
                            object_status_id = contracts.get("object_status_id")

                            available_to_bill, failed_contract_name = (
                                validate_balance_contract(
                                    contract_id, amount_to_bill, session_manager, releasable_amount
                                )
                            )

                            if not available_to_bill:
                                raise Exception(
                                    f"{ErrorCode.CONTRACT_BALANCE_ERROR.value} {failed_contract_name}"
                                )
                            else:
                                contract_repository = ContractRepository(session_manager)

                                iva = float(contract_subtotal_related) * tasa_iva
                                contract_total_related = float(iva) + float(contract_subtotal_related)

                                keys_contract_invoice = [
                                    "contract_invoice_id",
                                    "invoice_id",
                                    "contract_id",
                                    "amount_to_bill",
                                    "percentage",
                                    "total_amount",
                                    "subtotal_amount",
                                    "object_status_id",
                                ]
                                values_contract_invoice = [
                                    contract_invoice_id,
                                    invoice_id,
                                    contract_id,
                                    amount_to_bill,
                                    percentage,
                                    contract_total_related,
                                    contract_subtotal_related,
                                    object_status_id,
                                ]
                                dictionary_contract_invoice = deep_type_to_string(
                                    dict(zip(keys_contract_invoice, values_contract_invoice))
                                )
                                dictionary_contract_invoice['object_status_id'] = None
                                
                                try:
                                    contract_repository.contract_invoice_add(
                                        ContractsInvoice(**dictionary_contract_invoice)
                                    )

                                    contract_repository.update_paid_billing_amount_contract(
                                        {
                                            "column": "invoiced_amount",
                                            "contract_id": contract_id,
                                            "new_amount": contract_repository.billed_amount_contract(contract_id),
                                            "user": email
                                        }
                                    )
                                except Exception as e:
                                    logger.error(f"validate_balance_contract: {e}", exc_info=True, stack_info=True)
                                    session_manager.session.rollback()
                                    return Err(str(e))

                    cfdi_repository = CFDIRepository(session_manager)

                    if global_invoice.get("related_cfdis"):
                        for relationship in global_invoice["related_cfdis"]:
                            relationship["document_id"] = global_invoice.get("invoice_id")
                            relationship["object_status_id"] = Generico.ACTIVO.value
                            cfdi_rel =CfdisRelationship(**relationship)
                            cfdi_rel.created_by =  email
                            if relationship["cat_tiporelacion_sat_id"] != CatTipoRelacionSat.REPLACE_CFDI_04.value:
                                cfdi_rel.is_cancellation = False                           
                            cfdi_repository.cfdi_add_relationship(cfdi_rel)
                            
                            # Sustitucion sin cancelacion
                            # Se comentó el codigo porque se va a validar con el cliente las reglas de negocio
                            # is_cancellation = relationship.get("is_cancellation", False)
                            # if not is_cancellation:
                            #     cfdi_repository.change_status(Invoices,relationship["related_document_id"],Facturas.SUSTITUCION.value)

                    data_invoice_fixed.created_by = email
                    data_invoice_fixed.updated_by = email
                    data_invoice_fixed.invoice_id = data_invoice.invoice_id
                    repository.insert(data_invoice_fixed)

                    if (
                            data_invoice_fixed.rfc == Business_constants.RFC_GENERAL_PUBLIC
                            and general_public_info
                    ):
                        attribute_list = ["year"]
                        if validation_data(attribute_list, general_public_info):
                            return Err(f"Missing attribute: {str(attribute_list)}")
                        data_general_public = GeneralPublic(**general_public_info)
                    if data_general_public:
                        data_general_public.document_id = data_invoice.invoice_id
                        data_general_public.created_by = email
                        data_general_public.updated_by = email
                        repository.insert(data_general_public)

                    if data_invoice_classification:
                        invoice_classification_insert(
                            data_invoice_classification, data_invoice.invoice_id, repository
                        )

                    if global_invoice.get("subsidiary_id") != Subsidiaries.NACIONAL.value:
                        local_billing(session_manager, global_invoice)

                    if global_invoice.get("registers_addendas_headers"):
                        for register_header in global_invoice.get("registers_addendas_headers", []):
                            register_addendas_repository.add_header_register(
                                RegistersAddendasHeaders(**register_header)
                            )

                    manual_send = global_invoice.get("manual_send",False)

                    tracking = create_data_set_send(
                        global_invoice,
                        data_invoice,
                        data_invoice_details,
                        data_invoice_fixed,
                        general_public_info,
                        repository,
                        electronic_postmark_repository,
                        subsidiary_repository,
                        invoice_outer_repository,
                        manual_send,
                        context
                        )
                    
                    data = data_send(data, data_invoice, data_invoice_details, data_invoice_fixed, tasa_iva)
                    logger.info(f"request_id: {context['request_id']} - sending response: {deep_type_to_string(data)}")
                    DOMAIN_EVENTS[context["event"]][1]["data"] = deep_type_to_string(data)
                    results.append(f"Invoice created successfully: {str(tracking)}")

                except Exception as e:
                    raise Exception(e)

    except Exception as e:
        results.append(f"Error processing invoice data: {str(e)}")
        raise Exception(e)


    return results

def data_send(data, data_invoice, data_invoice_details, data_invoice_fixed, tasa_iva):
    for output_data in data.get('invoice'):
        output_data['object_status_id'] = data_invoice.object_status_id
        output_data['date_create'] = data_invoice.date_create
        output_data['date_invoice'] = data_invoice.date_invoice
        output_data['date_upgrade'] = data_invoice.date_upgrade
        output_data["iva_amount"] = data_invoice.iva_amount
        output_data["ieps_amount"] = data_invoice.ieps_amount
        output_data["iva_amount_withheld"] = data_invoice.iva_amount_withheld
        output_data["amount_retained"] = data_invoice.amount_retained
        output_data["payment_condition"] = data_invoice.payment_condition
        output_data["is_electronic"] = str(data_invoice.is_electronic)
        output_data["days_antiquity"] = data_invoice.days_antiquity
        output_data["cat_invoice_outer_id_id"] = None
        output_data['date_maturity'] = data_invoice.date_maturity
        output_data['date_block_customer'] = data_invoice.date_block_customer
        output_data["discount"] = str(data_invoice.discount)
        output_data["cost_center"] = str(data_invoice.cost_center)

    for out_put_detail in output_data.get('invoice_details'):
        for details in data_invoice_details:
            out_put_detail["quantity"] = details.get("quantity")
            out_put_detail["unit_price"]  = details.get("unit_price")
            out_put_detail["discount"] = float(round_up(to_fixed(details.get("discount","0")),4))
            out_put_detail["subtotal"] = round_up(to_fixed(float(out_put_detail["quantity"]) * float(out_put_detail["unit_price"])),4)
            out_put_detail["iva_amount"] = round_up(to_fixed(float(out_put_detail["subtotal"]) * float(tasa_iva)),4)
            out_put_detail["iva_amount_withheld"] = details.get("iva_amount_withheld", '0')
            out_put_detail["ieps_amount"] = details.get("ieps_amount", '0')
            iva_ieps = float(out_put_detail["subtotal"]) * float(out_put_detail["ieps_amount"])
            iva_witheld = float(out_put_detail["iva_amount_withheld"]) * float(out_put_detail["subtotal"])
            out_put_detail["total"] = (((float(out_put_detail["subtotal"]) + float(out_put_detail["iva_amount"])) -  float(out_put_detail["discount"])) - float(iva_witheld)) + float(iva_ieps)
            out_put_detail["ieps_amount"] =  iva_ieps
            out_put_detail["ieps_cat_taxes_id"] = details.get("ieps_cat_taxes_id")
            out_put_detail["withheld_iva_cat_taxes_id"] = details.get("withheld_iva_cat_taxes_id")
            out_put_detail["numero_identificacion"] = details.get("no_identificacion","0")
            out_put_detail["cost_center"] = details.get("cost_center","0")
            out_put_detail["discount"] = str(out_put_detail["discount"])
            out_put_detail["subtotal"] = str(out_put_detail["subtotal"])
            out_put_detail["iva_amount"] = str(out_put_detail["iva_amount"])
            out_put_detail["ieps_amount"] = str(out_put_detail["ieps_amount"])
            out_put_detail["total"] = str(out_put_detail["total"])
            
    out_put_fixed_data = output_data.get('invoice_fixed_data')
    out_put_fixed_data['indoor_number'] = data_invoice_fixed.indoor_number

    return data


def validate_balance_contract(contract_id, amount_to_bill, pSession_manager, releasable_amount=0):
    data_balance_repository = ContractRepository(pSession_manager)
    data_balance = data_balance_repository.get_contract_invoiced_amount(contract_id)

    has_balance = False

    if data_balance:
        contract_data = data_balance[0]
        contract_name = contract_data.get("contract_name", None)
        contract_amount = Decimal(contract_data.get("contract_amount", 0))
        invoiced_amount = Decimal(contract_data.get("invoiced_amount", 0))
        overbill_authorization = contract_data.get("overbill_authorization", False)
        overbill_amount = Decimal(contract_data.get("overbill_amount", 0))

        available_amount = contract_amount - invoiced_amount

        if overbill_authorization:
            available_amount += overbill_amount

        if releasable_amount:
            available_amount += Decimal(releasable_amount)

        has_balance = Decimal(amount_to_bill) <= available_amount

    return has_balance, contract_name

def get_releasable_subtotal_invoice(related_cfdis, contract_id, session_manager):
    invoice_ids = [related_cfdi.get("related_document_id") for related_cfdi in related_cfdis]
    contract_repository = ContractRepository(session_manager)
    return contract_repository.get_releasable_subtotal_contract_by_id(invoice_ids, contract_id)   

def local_billing(session_manager, invoice):
    if invoice.get("flat_fees"):
        flat_fees_repository = FlatFeeRepository(FlatFees, session_manager)
        flat_fee = FlatFees(**invoice.get("flat_fees"))
        flat_fee.object_status_id = FlatFee.FACTURADO.value
        flat_fees_repository.create_flat_fee(flat_fee)

    if invoice.get("not_air_sales_invoice"):
        not_air_sales_repository = NotAirSalesRepository(session_manager)
        for not_air_sale_invoice in invoice.get("not_air_sales_invoice"):
            not_air_sales_repository.add_not_air_sales_invoice(
                NotAirSaleInvoices(**not_air_sale_invoice)
            )
            not_air_sales_repository.set_sale_to_billed(
                not_air_sale_invoice.get("not_air_sale_detail_id")
            )

def create_data_set_send(
        data,
        data_invoice,
        data_invoice_details,
        data_invoice_fixed,
        data_general_public,
        repository,
        electronic_postmark_repository,
        subsidiary_repository,
        invoice_outer_repository,
        manual_send, 
        context
):
    try:
        is_exento = data.get("iva_cat_taxes_id", "") == Taxes.EXENTO.value

        fixed_data_set = FixedData(
            estado=data.get("invoice_fixed_data").get("state", ""),
            colonia=data.get("invoice_fixed_data").get("locality", ""),
            codigo_postal= replace_none(data_invoice_fixed.cp,""),
            calle=data.get("invoice_fixed_data").get("street", ""),
            localidad=data.get("invoice_fixed_data").get("locality", ""),
            municipio=data.get("invoice_fixed_data").get("borough", ""),
            numero_interior=replace_none(data.get("invoice_fixed_data").get("indoor_number", ""), ""),
            numero_exterior=data.get("invoice_fixed_data").get("outdoor_number", ""),
            pais=replace_none(data_invoice_fixed.country_sat_key, data_invoice_fixed.country),
            regimen_fiscal=data.get("invoice_fixed_data").get("regimen_fiscal_value"),
            usocfdi_sat=data.get("invoice_fixed_data").get("usocfdi_sat"),
            name=replace_none(data_invoice_fixed.name,""),
            rfc=replace_none(data_invoice_fixed.rfc,""),
            short_name=replace_none(data_invoice_fixed.short_name,"")
        )
        header_set = Header(
            iva = "" if is_exento else str(data_invoice.iva_amount),
            total=str(data_invoice.total),
            subtotal=str(data_invoice.subtotal),
            tipo_cambio = "1" if replace_none(data.get("moneda_value"), "") == "MXN" else replace_none(data_invoice.exchange_rate, ""),
            # tipo_cambio=replace_none(data_invoice.exchange_rate, ""),
            observaciones=replace_none(data_invoice.observations, ""),
            moneda=replace_none(data.get("moneda_value"), ""),
            sociedad="",
            ivapct= "" if is_exento else replace_none(str(data.get("tax_value")), ""),
            descuento=replace_none(str(data_invoice.discount), ""),
            forma_pago=replace_none(data.get("forma_pago_value"), "99"),
            metodo_pago=replace_none(data.get("metodo_pago_value"), ""),
            id_direccion_emision=replace_none(data.get("sender_address_id", "")),
            regimen_fiscal_emisor=replace_none(data.get("regimen_fiscal_emisor_value"), ""),
            domicilio_fiscal_receptor=replace_none(get_zipcode(subsidiary_repository,
                                                               data_invoice_fixed.rfc, data.get("company_id"),
                                                               data.get("subsidiary_id"),
                                                               data.get("zip_code_company"),
                                                               data_invoice_fixed.cp)),
            lugar_expedicion=replace_none(data.get("zip_code_company"), ""),
            num_cta_pago="",
            ri=replace_none(data.get("ri"), ""),
            residencia_fiscal=replace_none(replace_none(data_invoice_fixed.country_sat_key, data_invoice_fixed.country),""),
            serie=replace_none(data.get("serie_value", "")),
            id_externo=replace_none(invoice_outer_repository.get_invoice_outer_value(data.get("company_id"),data_invoice_fixed.customer_id,replace_none(data_invoice_fixed.cie_sap,""))),
            total_retenidos=replace_none(
                str(round_up_total_sat(float(data_invoice.iva_amount_withheld))), ""
            ),
            total_traslados=str(Decimal(data_invoice.iva_amount) + Decimal(data_invoice.ieps_amount)),
            incluir_domicilio_pdf="1" if data.get('show_address_pdf',"") else "",
            fixed_data=fixed_data_set,
            retencion=[],
            traslado=[],
            related_cfdi=[],
            num_reg_id_trib=replace_none(data_invoice.identificacion_trib, ""),
            manual_send= manual_send,
            condicion_pago=replace_none(data_invoice.payment_condition, ""),
        )

        general_public_set = {}

        if data_general_public:
            general_public_set = GeneralPublicData(
                meses=data_general_public["meses_value"],
                year=data_general_public["year"],
                perioricidad=data_general_public["perioricidad_value"],
            )
            header_set.data_general_data = general_public_set

        body_set = []
        renglon = 1
        ieps_to_head = False
        ieps_arr_details = []
        retencion_arr_details = []
        whitheld_to_head = False
        traslado_header_set = []
        retencion_header_set = []
        relations = []
        addenda_to_head = []
        addenda_to_body = []
        local_tax_fee = Decimal(0.0)
        local_tax_factor = None
        invoice_calculated_tax_withheld = Decimal(0.0)

        for details in data_invoice_details:
            cuenta_tercero_set = {}
            body = {}
            traslado_ieps_body = {}
            traslado_concepto_body_set = []
            retencion_body = Retencion()
            decimals = int(replace_none(details.get("decimals"), "4"))
            importe_ieps = Decimal(0.0)
            detail_quantity = details.get("quantity")
            detail_unit_price = details.get("unit_price")
            detail_calculated_local_tax = Decimal(0.0)
            detail_subtotal = Decimal(detail_quantity) * Decimal(detail_unit_price)
            

            if details.get("local_tax_factor"):
                local_tax_factor = details.get("local_tax_factor")
                local_tax_fee = Decimal(details.get("local_tax_fee", "0"))
                detail_calculated_local_tax = Decimal(detail_subtotal) * (local_tax_fee / 100)
                
            invoice_calculated_tax_withheld += detail_calculated_local_tax

            if details.get("ieps_amount"):
                if float(details.get("ieps_amount")) > 0:
                    base_ieps_detail = Decimal(0.0)
                    ieps_arr_details.append(details.get("ieps_amount"))
                    tasa_ieps_detail = details.get("ieps_amount", "")
                    importe_ieps = Decimal(round_up(float((float(details.get("quantity")) * float(details.get("unit_price")))  * float(tasa_ieps_detail)),decimals))
                    base_ieps_detail = Decimal(str(round_up(float(float(details.get("quantity"))* float(details.get("unit_price"))),decimals,)))

                    traslado_ieps_body = Traslado(
                        tasa_cuota=str(round_up(float(tasa_ieps_detail), decimals)),
                        base= str(round_up(base_ieps_detail,2)), 
                        importe=str(round_up(float(importe_ieps), decimals)),
                        factor="Tasa",
                        impuesto="003",
                        codigo_multiple="TrasladoConcepto",
                    )
                    ieps_to_head = True
                    traslado_concepto_body_set.append(traslado_ieps_body)

            traslado_body = Traslado(
                tasa_cuota= "" if is_exento else str(data.get('tax_number')),
                base=str(round_up(Decimal(
                    str(
                        (float(details.get("quantity")) *
                        float(details.get("unit_price"))) - 
                        float(details.get("discount")) + 
                        float(importe_ieps)
                    )),6)),
                importe= "" if is_exento else (str(round_up(
                    Decimal(
                        str(
                            float(data.get('tax_number')) *
                            (((float(details.get("quantity")) * 
                               float(details.get("unit_price"))) -  
                               float(details.get("discount"))) + 
                               float(importe_ieps))
                        )),decimals))),
                factor= "Exento" if is_exento else "Tasa",
                impuesto="002",
                codigo_multiple="TrasladoConcepto",
            )
            traslado_concepto_body_set.append(traslado_body)

            body = Body(
                objeto_impuesto=replace_none(details.get("objeto_impuesto"), ""),
                comentario=replace_none(details.get("description"), ""),
                cuenta_predial=replace_none(details.get("cuenta_predial_numero"), ""),
                cantidad=replace_none(details.get("quantity"), ""),
                concepto=replace_none(details.get("description"), ""),
                importe=str(round_up(str(float(details.get("quantity")) * float(details.get("unit_price"))),4)),
                precio_unitario=replace_none(details.get("unit_price"), ""),
                unidad_medida_m_u=replace_none(details.get("unidad_medida_m_u"), ""),
                producto_servicio=replace_none(details.get("producto_servicio_value"), ""),
                unidad_medida=replace_none(details.get("clave_unidad_value"), ""),
                descripcion=replace_none(details.get("description"), ""),
                descuento=replace_none(str(details.get("discount")), ""),
                traslado=traslado_concepto_body_set,
                renglon=str(renglon),
                retencion=[],
                addenda_body=[],
            )

            if details.get("registers_addendas_details"):
                for addenda_body in details.get("registers_addendas_details"):
                    addenda_to_body = AddendaValue(
                        key=str(addenda_body.get("pac_name")),
                        value=str(addenda_body.get("addenda_control_value")),
                    )
                    body.addenda_body.append(addenda_to_body)

            a_cuenta_tercero = details.get("invoice_cuenta_terceros")
            if a_cuenta_tercero:
                if validate_cuenta_terceros(a_cuenta_tercero):
                    cuenta_tercero_set = CuentaTerceros(
                        rfc=a_cuenta_tercero.get("rfc",""),
                        name=a_cuenta_tercero.get("name",""),
                        address=a_cuenta_tercero.get("cp",""),
                        regimen_fiscal=a_cuenta_tercero.get("regimenfiscal_sat",""),
                    )
                    body.cuenta_terceros = cuenta_tercero_set

            if details.get("iva_amount_withheld"):
                if float(replace_none(details.get("iva_amount_withheld"), "0")) > 0:
                    retencion_arr_details.append(details.get("iva_amount_withheld"))
                    retencion_body = Retencion(
                        tasa_cuota=str(round_up((details.get("iva_amount_withheld")),decimals)),
                        base=str(round_up((
                            float(
                                float(details.get("quantity"))
                                * float(details.get("unit_price"))
                            )),decimals)
                        ),
                        importe = str(round_up((float(details.get("quantity")) * float(details.get("unit_price")) * float(details.get("iva_amount_withheld"))), decimals)),
                        codigo_multiple="RetencionConcepto",
                        factor="Tasa",
                        impuesto="002",
                    )
                    whitheld_to_head = True
                    body.retencion.append(retencion_body)
            renglon += 1
            body_set.append(body)
        
        traslado_header_set = Traslado(
            tasa_cuota=str(data.get('tax_number')),
            base=str(round_up_total_sat(Decimal(data_invoice.subtotal) + Decimal(data_invoice.ieps_amount) - Decimal(data_invoice.discount))),
            importe=str(data_invoice.iva_amount),
            factor= "Exento" if is_exento else "Tasa",
            impuesto="002",
            codigo_multiple="TrasladoConcepto",
        )
        header_set.traslado.append(traslado_header_set)

        if ieps_to_head:
            ieps_arr_details = list(set(ieps_arr_details))
            for traslado_ieps in ieps_arr_details:
                traslado_header_set = Traslado(
                    tasa_cuota=str(traslado_ieps),
                    base=str(round_up_total_sat(float(data_invoice.subtotal))),
                    importe=str(round_up_total_sat(float(data_invoice.ieps_amount))),
                    factor="Tasa",
                    impuesto="003",
                    codigo_multiple="cfdiImpuestos",
                )
                header_set.traslado.append(traslado_header_set)

        if whitheld_to_head:
            retencion_arr_details = list(set(retencion_arr_details))
            for retencion_whitheld in retencion_arr_details:
                retencion_header_set = Traslado(
                    tasa_cuota="",
                    base="",
                    factor="",
                    importe=str(round_up_total_sat(float(data_invoice.iva_amount_withheld))),
                    impuesto="002",
                    codigo_multiple="cfdiImpuestos",
                )
                header_set.retencion.append(retencion_header_set)

        if data.get("related_cfdis"):
            for relationship in data.get("related_cfdis"):
                relations = RelatedCFDI(
                    relation_type=str(relationship.get("clave_tipo_relacion_sat")),
                    uuid_postmark=str(relationship.get("uuid_postmark_related")),
                )
                header_set.related_cfdi.append(relations)
            
        if data.get("registers_addendas_headers"):
            for addenda_head in data.get("registers_addendas_headers"):
                addenda_to_head = AddendaValue(
                    key=str(addenda_head.get("pac_name")),
                    value=str(addenda_head.get("addenda_control_value")),
                )
                header_set.addenda_header.append(addenda_to_head)

        if data.get("import_retained") or invoice_calculated_tax_withheld:
            tasa_retencion = data.get("import_retained", {}).get("amount_retained", "0")
            tipo_retencion = data.get("import_retained", {}).get("type_retained", "")
            importe_retencion = None
            
            if invoice_calculated_tax_withheld:
                importe_retencion = invoice_calculated_tax_withheld
            else:
                importe_retencion = import_retained_calculations(float(tasa_retencion), tipo_retencion, float(header_set.subtotal))

            tasa = 0

            if local_tax_factor:
                tasa = float(local_tax_fee)
            else:
                tasa = float(tasa_retencion)

            impuesto_local = round(float(header_set.subtotal) * tasa / float(importe_retencion), 0)

            impuesto_local_header = ImpuestoRetencionLocal(
                codigo_multiple="RetencionesLocales",
                importe=str(round(importe_retencion, 2)),
                imp_loc_retenido=(f"RETENCIÓN DEL {tasa} AL MILLAR") if impuesto_local == 1000 else (
                    f"Derecho de {tasa}%"),
                tasa_retencion=replace_none(str(float(tasa) / 10), "0.0")
            )
            header_set.retencion_local = impuesto_local_header

        id = data_invoice.invoice_id
        document_type_id = DocumentTypes.FACTURA.value
        data_electronic_postmark, electronic_next_val = (
            electronic_postmark_repository.generate_electronic_postmark_data(
                id, document_type_id
            )
        )

        electronic_postmark_transfer = ElectronicPostmarkSend(
            cfdi_id=data_electronic_postmark["cfdi_id"],
            electronic_postmark_id=data_electronic_postmark["electronic_postmark_id"],
            tracking_folio=data_electronic_postmark["tracking_folio"],
        )

        xml_set = XmlSet(
            header=header_set,
            body=body_set,
            electronic_postmark=electronic_postmark_transfer,
        )
        
        xml_data = deep_type_to_string(xml_set.model_dump())
        
        print("------------------------")
        logger.info(f"{xml_data}")
        print("------------------------")

        DOMAIN_EVENTS[context["event"]][0]["data"] = xml_set.model_dump()

        if IS_PYTEST:
            insert_xml_into_mongo(xml_data)
        
        return electronic_next_val

    except Exception as e:
        logger.info(f"request_id: {context['request_id']} - sending response: {deep_type_to_string(data)}")
        logger.error(f"Unexpected error: {str(e)}", exc_info=True, stack_info=True)
        raise Exception(e)

def import_retained_calculations(amount_retained, type_retained, subtotal):        
    if type_retained.upper() == "MILLAR":
        percentage_value = amount_retained / 1000
        return float(subtotal) * percentage_value
    elif type_retained.upper() == "PORCENTAJE" or type_retained.upper() == "TASA":
        return (amount_retained / 100) * subtotal
    return 0

def flight_plane_create(data, email, detail: InvoiceDetails, repository):
    data["object_status_id"] = Generico.ACTIVO.value
    data_flight_plan = FlightPlan(**data)

    # Formatear fecha al tipo de dato en BD
    flight_date = pendulum.from_format(data_flight_plan.flight_date, "DD-MM-YYYY", tz=TZ)
    data_flight_plan.flight_date = flight_date.start_of("day")

    try: 
        data_flight_plan.flight_plan_id = data_flight_plan.flight_plan_id
        data_flight_plan.invoice_id = detail.invoice_id
        data_flight_plan.invoice_detail_id = detail.invoice_detail_id

        data_flight_plan.created_by = email
        data_flight_plan.updated_by = email
        repository.insert(data_flight_plan)
        return Ok("Flight Plan created successful")
    except Exception as e:
            return Err(ErrorCode.EVENT_NOT_FOUND.value)

def invoices_details_insert(
        data, email, invoice_id, tasa_iva, exchange_rate, repository, register_addendas_repository, session_manager
):
    try:

        for details in data:
            quantity = details.get("quantity")
            unit_price = details.get("unit_price")
            discount = float(round_up(details.get("discount","0"),4))
            # subtotal = round_up_total_sat((float(quantity) * float(unit_price)))
            subtotal =  Decimal(round_up(quantity,4)) * Decimal(round_up(unit_price,4))        
            subtotal = float(subtotal)
            iva = round_up_total_sat(float(subtotal) * float(tasa_iva))
            tasa_iva_witheld = details.get("iva_amount_withheld", 0)
            tasa_iva_ieps = details.get("ieps_amount", 0)
            iva_ieps = float(subtotal) * float(tasa_iva_ieps)
            iva_witheld = float(tasa_iva_witheld) * float(subtotal)
            local_tax_withheld = (Decimal(str(subtotal)) * (Decimal(details.get("local_tax_fee", "0")) / 100))
            total = round_up_total_sat(((((float(subtotal) + float(iva)) - discount) - iva_witheld) + iva_ieps) - float(local_tax_withheld))
            invoice_detail_id = details.get("invoice_detail_id")

            detail = InvoiceDetails(
                created_by=email,
                updated_by=email,
                invoice_id=invoice_id,
                invoice_detail_id=invoice_detail_id,
                numero_identificacion=details.get("no_identificacion","0"),
                quantity=quantity,
                unit_price=unit_price,
                subtotal= round_up_total_sat(subtotal),
                total=round_up_total_sat(total),
                cat_claveunidad_sat_id=details.get("cat_claveunidad_sat_id",""),
                cat_producto_servicio_id=details.get("cat_producto_servicio_id",""),
                description=details.get("description",""),
                cuenta_predial_numero=details.get("cuenta_predial_numero",""),
                objeto_impuesto=details.get("objeto_impuesto",""),
                discount=discount,
                iva_amount=round_up_total_sat(iva),
                iva_amount_withheld=iva_witheld,
                withheld_iva_cat_taxes_id=details.get("withheld_iva_cat_taxes_id"),
                ieps_amount=iva_ieps,
                ieps_cat_taxes_id=details.get("ieps_cat_taxes_id"),
                cost_center=details.get("cost_center", None),
                local_tax_factor=details.get("local_tax_factor", None),
                local_tax_type=details.get("local_tax_type", None),
                local_tax_fee=details.get("local_tax_fee", None),
                local_tax_withheld=local_tax_withheld,
            )
            
            if details.get("flight_plan"):
                flight_plane_create(
                    details.get("flight_plan"),
                    email,
                    detail,
                    repository
                )

            repository.insert(detail)
            a_cuenta_terceros = details.get("invoice_cuenta_terceros")

            if(details.get("registers_addendas_details")):
                for addenda_detail in details.get("registers_addendas_details"):
                    register_addendas_repository.add_details_register(
                        RegistersAddendasDetails(**addenda_detail)
                    )

            if a_cuenta_terceros:
                invoice_cuenta_terceros(
                    a_cuenta_terceros, invoice_id, detail.invoice_detail_id, repository
                )
        return Ok(True)
  
    except Exception as e:
        logger.error(f"Unexpected error: {str(e)}", exc_info=True, stack_info=True)
        return Err(f"Unexpected error: {str(e)}")

def invoice_classification_insert(data, invoice_id, repository):
    try:
        if validate_invoice_classification(data):
            data.invoice_id = invoice_id
            data.created_by = USER_ACTIONS
            data.updated_by = USER_ACTIONS
            repository.insert(data)
        return Ok(True)
    except Exception as e:
        return Err(f"Unexpected error: {str(e)}")

def invoice_changes_updates(data, invoice_id, repository):
    try:
        if validate_invoice_classification(data):
            data.invoice_id = invoice_id
            data.created_by = USER_ACTIONS
            data.updated_by = USER_ACTIONS
            data.object_status_id = None
            repository.insert(data)
        return Ok(True)
    except Exception as e:
        return Err(f"Unexpected error: {str(e)}")

def invoice_cuenta_terceros(data, invoice_id, invoice_detail_id, repository):
    try:
        if validate_cuenta_terceros(data):
            cuenta_tercero = InvoiceCuentaTerceros(**data)

            cuenta_tercero.invoice_id = invoice_id 
            cuenta_tercero.invoice_detail_id = invoice_detail_id
            cuenta_tercero.created_by = USER_ACTIONS
            cuenta_tercero.updated_by = USER_ACTIONS

            repository.insert(cuenta_tercero)

        return Ok(True)
    except Exception as e:
        return Err(f"Unexpected error: {str(e)}")

def calculate_local_tax(data, invoice_id, repository):
    print("calculate_local_tax")
	


@register_action("billing-collect.invoice.list.in")
def invoices_list(data, context):
    try:
        with SessionManager() as session_manager:
            repository = InvoiceRepository(Invoices, session_manager)
            filter = FilterBilling(**data)
            if filter.action_type == "credit_notes_filtered":
                return Ok(repository.get_invoices_for_credit_notes(filter))

        return Ok(repository.get_invoices_by_filters(filter))

    except IntegrityError as e:
        logger.error(
            f"Error de integridad de datos: {e}", stack_info=True, exc_info=True
        )
        return Err(ErrorCode.ERROR_INTEGRITY.value)


@register_action("billing-collect.invoices-by-company-client-year.list.in")
def get_invoices_by_company_client_year(data, context):
    logger.debug(f"Data: {data}")
    try:
        with SessionManager() as session_manager:
            repository = FilteredInvoiceRepository(Invoices, session_manager)
            filter = FilterInvoicesByCompanyClientYear(**data)  
            results = repository.get_invoices_by_company_client_year(filter)
            return Ok(results)
        
    except IntegrityError as e:
        logger.error(f"Data integrity error: {e}", stack_info=True, exc_info=True)
        return Err(ErrorCode.ERROR_INTEGRITY.value)

@register_action("billing-collect.status-by-object.list.in")
def status_by_object_list(data, context):
    try:
        with SessionManager() as session_manager:
            repository = CatObjectRepository(ObjectStatus, session_manager)
            filter = FilterStatusByObject(**data)
        return Ok(repository.get_status_by_objects(filter))

    except IntegrityError as e:
        logger.error(
            f"Error de integridad de datos: {e}", stack_info=True, exc_info=True
        )
        return Err(ErrorCode.ERROR_INTEGRITY.value)

@register_action("billing-collect.invoice-detail.list.in")
def invoice_detail_list_by_invoice_id(data, context):
    invoice_id = 0
    for item in data.get("invoice"):
        invoice_id = item.get("invoice_id")

    try:
        with SessionManager() as session_manager:
            repository = InvoiceRepository(InvoiceDetails, session_manager)
            # Llamamos al método que ya se encarga de toda la lógica en el repositorio
            formatted_results = repository.get_invoice_detail_by_invoice_id(invoice_id)

        return Ok(formatted_results)

    except Exception as e:
        return Err(f"Unexpected error: {str(e)}")

@register_action("billing-collect.invoice-short-detail.list.in")
def invoice_detail_list_by_invoice_id(data, context):
    invoice_id = 0
    for item in data.get("invoice"):
        invoice_id = item.get("invoice_id")

    try:
        with SessionManager() as session_manager:
            repository = InvoiceRepository(InvoiceDetails, session_manager)
            formatted_results = repository.get_short_invoice_details_by_invoice_id(invoice_id)

        return Ok(formatted_results)

    except Exception as e:
        return Err(f"Unexpected error: {str(e)}")


@register_action("billing-collect.invoice-classification-by-invoice-id.list.in")
def invoice_classification_list_by_invoice_id(data, context):
    try:
        invoice_id = data.get("invoice_id", None)
        with SessionManager() as session_manager:
            repository = InvoiceRepository(InvoiceClassification, session_manager)
            results = repository.get_invoice_classification_by_invoice_id(invoice_id)

            formatted_results = [
                replace_to_str(
                    {column: getattr(result, column) for column in result._fields}
                )
                for result in results
            ]

        return Ok(formatted_results)
    except Exception as e:
        return Err(f"Unexpected error: {str(e)}")

@register_action("billing-collect.object-status.get.in")
def get_object_status_id(data, context):
    try:
        with SessionManager() as session_manager:
            repository = InvoiceRepository(Invoices, session_manager)

            results = repository.get_object_status_ids()

            results = [replace_to_str(data) for data in results]

            return Ok(results)
    except Exception as e:
        return Err(f"Unexpected error: {str(e)}")

@register_action("billing-collect.relatioship-invoice-cfdi.search.in")
def get_invoice_relationship_search_cfdi(filter, context):
    try:
        event = context["event"]

        if not (
                (filter.get("date_invoice_init") or filter.get("date_invoice_end"))
                and filter.get("company_id")
                and filter.get("subsidiary_id")
        ):
            return Err(ErrorCode.MISSING_ARGUMENTS.value)
        

        if filter.get("date_invoice_init"):
            filter["date_invoice_init"] = datetime.strptime(
                filter["date_invoice_init"], "%d/%m/%Y"
            ).date()
        if filter.get("date_invoice_end"):
            filter["date_invoice_end"] = datetime.strptime(
                filter["date_invoice_end"], "%d/%m/%Y"
            ).date()

        filters = FilterInvoiceForCFDIRelationship(**filter)

        with SessionManager() as session_manager:
            invoice_repo = InvoiceRepository(Invoices, session_manager)
            results = invoice_repo.get_relationship_cfdi_filter(filters)

            return Ok(results)

    except Exception as e:
        logger.error(f"Error executing action {event}: {e}", exc_info=True)
        return Err(ErrorCode.INVALID_DATA.value)

@register_action("billing-collect.policy-by-clasification.search.in")
def get_policy_name_by_classification(_filterpolicybyclassification, context):
    filters = FilterPolicyByClassification(**_filterpolicybyclassification)
    with SessionManager() as session_manager:
        invoice_repo = InvoiceRepository(PolicySetup, session_manager)
        filter_results = invoice_repo.get_policy_name_by_classification(filters)

        return Ok(filter_results)

@register_action("billing-collect.tax-by-subsidiary.get.in")
def get_taxes_by_subsidiary(filter, context):
    filter_taxes = FilterBilling(**filter)
    with SessionManager() as session_manager:
        cat_tax_repository = CatTaxesRepository(CatTaxes, session_manager)

        results = cat_tax_repository.get_tax_by_subsidiary(filter_taxes)
        formatted_results = [
            replace_to_str(
                {column: getattr(result, column) for column in result._fields}
            )
            for result in results
        ]

        return Ok(formatted_results)

@register_action("billing-collect.invoice-external.create.in")
def invoice_external_created(data, context):
    try:
        system_id = data["system_id"]
        header_data = data["headerInvoiceData"]
        detail_data_list = data["detailInvoiceData"]
        relation_data = data["relations"]
        request_id = context.get("request_id")
        if is_valid_uuid(request_id):
            request_id = Binary.from_uuid(uuid.UUID(request_id))
        else:
            return Err(ErrorMessage.REQUEST_INVOICE_NOT_FOUND.value)

        consolidated_data = {
            "_id": request_id,
            "system_id": system_id,
            "created_by": context["email"],
            "created_at": datetime.now(),
            "updated_by": context["email"],
            "updated_at": datetime.now(),
            "headerInvoiceData": header_data,
            "detailInvoiceData": detail_data_list,
            "relations": relation_data,
        }

        with NoSQLSessionManager(SCHEMA_BILLING) as session_manager:
            repository = MongoManger(session_manager)

            repository.insert_one(
                "consolidated_invoices", consolidated_data
            )

            return Ok(OkMessage.SUCCESSFUL_OPERATION.value)

    except ValueError as e:
        logger.error(f"ValueError in invoice_external_created: {str(e)}", exc_info=True, stack_info=True)
        return Err(ErrorMessage.INVALID_DATA.value)

@register_action("billing-collect.invoice-changes.update.in")
def invoice_update(data, context):
    invoices = data.get("invoice", [])

    with SessionManager() as session_manager:
        repository = InvoiceRepository(Invoices, session_manager)

        invoice_details = invoices[0].get("invoice_details", [])
        
        invoice_classification = invoices[0].get("invoice_classification", {})
        
        repository.update_invoice(
            Invoices(**invoices[0]),  
            [InvoiceDetails(**detail) for detail in invoice_details] if invoice_details else [], 
            InvoiceClassification(**invoice_classification))
    
    return Ok("Invoice updated successfully")

@register_action("billing-collect.document.cancellation.in")
def document_cancellation(data, context):
    with SessionManager() as session_manager:
        event = context.get("event")
        invoice_repository = InvoiceRepository(Invoices, session_manager)
        cfdi_repository = CFDIRepository(session_manager)
        electronic_postmark_repository = ElectronicPostmarkRepository(session_manager)
        invoice_fixed_data_repository = InvoiceFixDataRepository(InvoiceFixData, session_manager)
        credit_note_fixed_data_repository = CreditNoteFixedDataRepository(session_manager)

        logger.info(f"data_input", data)
        logger.info(f"data_input", data.get("general_cancellation_data"))

        match(data.get("interfactura_cancellation_data").get("type_doc_uuid")):
            case DocumentTypes.FACTURA.value:
                #cambiar esto
                if (not invoice_repository.check_invoice_usage(data["general_cancellation_data"]["document_uuid"]).value):
                    return Err(ErrorCode.INVOICE_ALREADY_USED.value)
                elif(data.get("cancellation_type") == "SUST"):#sustitcuin
                    result = cfdi_repository.cancel_document(data, context, Invoices, Facturas.ENV_CANCELACION.value)
                elif(data.get("cancellation_type","") == ""):#solicitud de cancelacion
                    result = cfdi_repository.cancel_document(data, context, Invoices, Facturas.ENV_CANCELACION.value)
                else:#sustitucion sin cancelacion
                    result = cfdi_repository.cancel_document(data, context, Invoices, Facturas.CANCELADA_POR_SUSTITUCION.value)
                
                invoice_fixed_data_repository.update_date_sent_cancel(data)
            case DocumentTypes.NOTA_CREDITO.value:
                result = cfdi_repository.cancel_document(data, context, CreditNote, NotasDeCredito.ENV_CANCELACION.value)
                credit_note_fixed_data_repository.update_date_sent_cancel(data)
            case _:
                return Err(ErrorCode.NOT_SUPPORTED_DOCUMENT.value)

        match (data.get("cancellation_type")):
            case "SUST":
                new_uuid_sat_id_cancel_data = []
                for r in result:
                    
                    logger.info("RESPONSE DE R ", r)
                    logger.info(r["uuid_postmark"])
                    logger.info("------------------")
                    logger.info(r)

                    electronic_postmark = electronic_postmark_repository.generate_electronic_postmark_data(
                        r["new_uuid_sat_cancel"], 
                        data.get("interfactura_cancellation_data").get("type_doc_uuid"),
                        "BAJA"
                    )
                    logger.info(r)
                    data["general_cancellation_data"]["request_id"] = ""
                    data["general_cancellation_data"]["electronic_postmark_id"] = ""
                    data["interfactura_cancellation_data"]["sat_uuid"] = r["uuid_postmark"]
                    data["interfactura_cancellation_data"]["cancellation_reason"] = r["cat_motivo_cancelacion"] if r["cat_motivo_cancelacion"] else ""
                    new_uuid_sat_id_cancel_data.append(f"{r['new_uuid_sat_cancel']}|{electronic_postmark[0]['tracking_folio']}|{electronic_postmark[0]['electronic_postmark_id']}")

                data["interfactura_cancellation_data"]["new_uuid_sat"].clear()
                data["interfactura_cancellation_data"]["new_uuid_sat"].extend(new_uuid_sat_id_cancel_data)
            case _:
                if data.get("interfactura_cancellation_data").get("new_uuid_sat"):
                    for new_uuid in data.get("interfactura_cancellation_data").get("new_uuid_sat"):
                        cfdi_repository.cfdi_add_relationship(
                            CfdisRelationship(**{
                                "cfdi_relationship_id": uuid7(),
                                "document_id": new_uuid,
                                "related_document_id": data.get("general_cancellation_data").get("document_uuid"),
                                "cat_document_type_id": data.get("interfactura_cancellation_data").get("type_doc_uuid"),
                                "is_cancellation": True,
                            })
                        )

                electronic_postmark = electronic_postmark_repository.generate_electronic_postmark_data(
                    data.get("general_cancellation_data").get("document_uuid"),
                    data.get("interfactura_cancellation_data").get("type_doc_uuid"),
                    "BAJA"
                )

                data["general_cancellation_data"]["request_id"] = electronic_postmark[0]["tracking_folio"]
                data["general_cancellation_data"]["electronic_postmark_id"] = electronic_postmark[0]["electronic_postmark_id"]
                data["interfactura_cancellation_data"]["sociedad_emisora_uuid"] = result[0]["company_id"]
                data["interfactura_cancellation_data"]["sat_uuid"] = result[0]["uuid_postmark"]
                data["interfactura_cancellation_data"]["cancellation_reason"] = result[0]["cat_motivo_cancelacion"] if \
                    result[0]["cat_motivo_cancelacion"] else ""
        
        request_id = context.get("request_id", "")
        logger.info(f"Event name: {event} - request_id: {request_id} - response: {data}")
        if "cancellation_type" in data:
            del data["cancellation_type"]
        DOMAIN_EVENTS[event][0]["data"] = deep_type_to_string(data)
        
        return Ok("Cancelled document successfully")

@register_action("billing-collect.document.set-uncollectible.in")
def set_uncollectible(data, context):
    with SessionManager() as session_manager:
        invoice_repository = InvoiceRepository(Invoices, session_manager)

        response = invoice_repository.set_uncollectible(data.get("invoice_ids"))
        request_id = context.get("request_id", "")
        logger.info(f"Event name: billing-collect.document.set-uncollectible.in request_id: {request_id} - response: {response}")
        DOMAIN_EVENTS["billing-collect.document.set-uncollectible.in"][0]["data"] = (
            deep_type_to_string(data)
        )

    return Ok(response)

@register_action("billing-collect.document.force-cancellation.in")
def force_cancel_document(data, context):
    with SessionManager() as session_manager:
        event = context.get("event")
        match data.get("interfactura_cancellation_data").get("type_doc_uuid"):
            case DocumentTypes.FACTURA.value:
                invoice_repository = InvoiceRepository(Invoices, session_manager)
                invoice_repository.force_cancel_invoice(data, context["email"])

                #Actualizacion saldo contrato
                try:
                    contracts = ContractRepository(session_manager)
                    contracts_ids = contracts.get_contracts_invoice_id(data.get("general_cancellation_data").get("document_uuid"))
                    for contract_id in contracts_ids:
                        contracts.update_paid_billing_amount_contract(
                            {
                                "contract_id": contract_id,
                                "column": "invoiced_amount",
                                "new_amount": contracts.billed_amount_contract(contract_id),
                                "user": context["email"]
                            }
                        )
                    # reestablecer el saldo de la factura
                    balance_invoice = invoice_repository.get_by_id(data.get("general_cancellation_data").get("document_uuid")).total
                    logger.debug(f"force cancel invoice: balance_invoice: {balance_invoice}")
                    invoice_repository.update_balance_column(data.get("general_cancellation_data").get("document_uuid"), balance_invoice)
                except Exception as e:
                    logger.error(f"Update Balance Contract: {e}", exc_info=True, stack_info=True)
                    return Err(f"{ErrorMessage.UNEXPECTED_ERROR.value}: {e}")
                
            case DocumentTypes.NOTA_CREDITO.value:
                credit_note_repository = CreditNoteRepository(session_manager)
                credit_note_repository.force_cancel_credit_note(data, context["email"])

                #Actualizacion saldo contrato
                try:
                    contracts = ContractRepository(session_manager)
                    contracts_ids = contracts.get_contracts_credit_note_id(data.get("general_cancellation_data").get("document_uuid"))
                    for contract_id in contracts_ids:
                        contracts.update_paid_billing_amount_contract(
                            {
                                "contract_id": contract_id,
                                "column": "invoiced_amount",
                                "new_amount": contracts.billed_amount_contract(contract_id),
                                "user": context["email"]
                            }
                        )

                        contracts.update_paid_billing_amount_contract(
                            {
                                "contract_id": contract_id,
                                "column": "paid_amount",
                                "new_amount": contracts.paid_amount_contract(contract_id),
                                "user": context["email"]
                            }
                        )
                except Exception as e:
                    logger.error(f"Update Balance Contract: {e}", exc_info=True, stack_info=True)
                    return Err(f"{ErrorMessage.UNEXPECTED_ERROR.value}: {e}")
        electronic_postmark = ElectronicPostmarkRepository(session_manager)
        tracking_folio = electronic_postmark.get_tracking_folio_by_cfdi_id(data.get("general_cancellation_data").get("document_uuid"))
        data["general_cancellation_data"]["request_id"] = str(tracking_folio)
        request_id = context.get("request_id", "")
        logger.info(f"Event name: {event} - request_id: {request_id} - response: {data}")
        DOMAIN_EVENTS[event][0]["data"] = deep_type_to_string(data)       
        return Ok("Document cancelled")

@register_action("billing-collect.cfdi.is.used.get.in")
def check_payment_usage(data, context):
    with SessionManager() as session_manager:
        invoice_repository = InvoiceRepository(Invoices, session_manager)
        return invoice_repository.check_invoice_usage(data.get("invoice_id"))

@register_action("billing-collect.postmarked.out")
def check_postmark_out(data, context):
    with SessionManager() as session_manager:
        cfdis_repository = CFDIRepository(session_manager)
        electronic_postmark = ElectronicPostmarkRepository(session_manager)
        cfdis_relation = []       
        if data.get("operation_type") != "ALTA":
            return Err(ErrorCode.NOT_SUPPORTED_DOCUMENT.value)
        match(data.get("cat_document_type_id")):
            case DocumentTypes.FACTURA.value:
                invoice_repository = InvoiceRepository(Invoices, session_manager)
                result = cfdis_repository.get_cfdi_related_documents(data, Invoices)
                if not result:
                    return Err(ErrorCode.NOT_SUPPORTED_DOCUMENT.value)
                errores = []
              
                for idx , new_uuid_sat in enumerate(result["new_uuid_sat"]):
                    invoice_status = invoice_repository.get_invoice_status(new_uuid_sat)
                    if invoice_status is None or str(invoice_status) in (Facturas.CANCELADO.value, Facturas.CANCELADA_POR_SUSTITUCION.value):
                        cfdis_repository.change_status(Invoices, new_uuid_sat, Facturas.CANCELADA_POR_SUSTITUCION.value)
                        errores.append(new_uuid_sat)
                    else:
                        cfdis_relation.append(new_uuid_sat)
               
                if errores and not cfdis_relation:
                    return Err(ErrorCode.CFDI_ALREADY_CANCELLED.value)

            case DocumentTypes.NOTA_CREDITO.value:
                credit_note_repository = CreditNoteRepository(session_manager)
                result = cfdis_repository.get_cfdi_related_documents(data, CreditNote)
            case _:
                return Err(ErrorCode.NOT_SUPPORTED_DOCUMENT.value)
        
        json = {
            "cancellation_type": "SUST",
            "general_cancellation_data": {
                "document_uuid": data.get("cfdi_id"),
            },
            "interfactura_cancellation_data": {
                "sat_uuid": data.get("uuid_postmark"),
                "sociedad_emisora_uuid": result["company_id"],
                "type_doc_uuid": data.get("cat_document_type_id"),
                "cancellation_reason_uuid": "019051f1-c331-7134-94a3-ad53da1a9249",
                "new_uuid_sat": cfdis_relation if cfdis_relation else result["new_uuid_sat"]
            }
        }
        response = document_cancellation(json, context)
        return response

@register_action("billing-collect.invoice.created")
def invoice_created(data, context):
    try:    
        with SessionManager() as session_manager:    
            invoices = data.get("invoice", [])
            invoice_repository = InvoiceRepository(Invoices, session_manager)
                    
            invoice = invoice_repository.get_invoice_for_sync(invoices[0].get("invoice_id"))

            invoice_dict = invoice.model_dump(
                exclude_none=True,
                include={
                    "invoice_id",
                    "folio",
                    "date_invoice",
                    "object_status_id",
                    "customer_id",
                    "company_id",
                    "subsidiary_id",
                    "cat_moneda_sat_id",
                    "total",
                    "subtotal",
                    "iva_amount",
                    "iva_cat_taxes_id",
                    "balance",
                    "observations",
                    "created_at",
                    "created_by",
                    "updated_at",
                    "updated_by",
                    "link_invoices_detail",
                    "link_invoices_fix_data",
                }
            )

            invoice_dict['invoice_details'] = [
                detail.model_dump(exclude_none=True)
                for detail in (invoice.link_invoices_detail or [])
            ]

            if invoice.link_invoices_fix_data:
                invoice_dict['invoice_fixed_data'] = invoice.link_invoices_fix_data.model_dump(exclude_none=True)
            else:
                invoice_dict['invoice_fixed_data'] = {}


            invoice_dict['customer'] = (
                invoice.customer.model_dump(exclude_none=True)
                if invoice.customer else {}
            )
            
            print("invoice.link_contract_invoice", invoice.link_contract_invoice)
            
            contract_repo = ContractRepository(session_manager)
            contracts_ids = contract_repo.get_contracts_invoice_id(invoice.invoice_id)
            invoice_dict['contract_invoice'] = [
                {"contract_id": str(cid)} for cid in (contracts_ids or [])
            ]

            if invoice.customer.link_customer_name:
                invoice_dict['customer_names'] = [
                    cn.model_dump(exclude_none=True)
                    for cn in invoice.customer.link_customer_name
                ]
            else:
                invoice_dict['customer_names'] = []

            invoice_dict['company'] = (
                invoice.company.model_dump(exclude_none=True)
                if invoice.company else {}
            )

            invoice_dict['status'] = (
                invoice.status.model_dump(exclude_none=True)
                if invoice.status else {}
            )

            if invoice.status:
                invoice_dict['cat_status'] = invoice.status.cat_status.model_dump(exclude_none=True)
            else:
                invoice_dict['cat_status'] = {}
            
            invoice_dict['moneda'] = (
                invoice.cat_moneda_sat.model_dump(exclude_none=True)
                if invoice.cat_moneda_sat else {}
            )
            
            if invoice.subsidiary:
                subs = invoice.subsidiary
                invoice_dict['subsidiary'] = {
                    "subsidiary_id": str(subs.subsidiary_id),
                    "name": subs.name,
                    "short_name": subs.short_name,
                    "long_name": subs.long_name
                }
            else:
                invoice_dict['subsidiary'] = {}
            
            invoice_external_repository = InvoiceExternalRepository()
            
            print("invoice_dict", invoice_dict)
            
            invoice_sync = {
                "event": "billing-collect.invoice.created",
                "invoice_id": invoice_dict.get("invoice_id"),
                "customer_id": invoice_dict.get("customer_id"),
                "date_invoiceid": f"{invoice_dict.get('date_invoice')}-{invoice_dict.get('invoice_id')}",
                "balance": invoice_dict.get("balance"),
                # "cat_country_id": cat_country_id,
                "cat_moneda_sat_id": invoice_dict.get("cat_moneda_sat_id"),
                "company_id": invoice_dict.get("company_id"),
                "company_name": invoice_dict.get("company").get("name"),
                # "contract_id": None, # De contract_invoice.contract_id
                # "contract_short_name": contract_short_name, # De contract_invoice.short_name
                "name": invoice_dict.get("customer").get("name"),
                "customer_short_name": invoice_dict.get("customer").get("short_name"),
                # "customer_name": customer_name, # de name de customer_names
                "date_invoice": invoice_dict.get("date_invoice"),
                "folio": invoice_dict.get("folio"),
                "formated_folio": invoice_dict.get("invoice_fixed_data").get("formatted_folio", None),
                "invoice_status": invoice_dict.get("cat_status").get('name'),
                # "inv_object_status": invoice.get("inv_object_status"),
                # "inv_object_status_id": inv_object_status_id,
                "iva_cat_taxes_id": invoice_dict.get("iva_cat_taxes_id"),
                # "iva_tax_percentage": iva_tax_percentage,
                "moneda": invoice_dict.get("moneda").get("short_name"),
                "month": int(invoice_dict.get('date_invoice').strftime("%m")),
                "object_status_id": invoice_dict.get("object_status_id"),
                "observations": invoice_dict.get("observations"),
                # "pais": invoice_fixed_data_country,
                "payment_record_id": None,
                "pdfUrl": None,
                # "region": invoice_fixed_data_region_name,
                # "region_id": invoice_fixed_data_region_id,
                "subsidiary_id": invoice_dict.get("subsidiary_id"),
                "subsidiary_name": invoice_dict.get("subsidiary").get("name"),
                "subtotal": invoice_dict.get("subtotal"),
                "total": invoice_dict.get("total"),
                "created_at": invoice_dict.get("created_at", None),
                "created_by": invoice_dict.get("created_by", None),
                "updated_at": invoice_dict.get("updated_at", None),
                "updated_by": invoice_dict.get("updated_by", None),
            }
            
            print("billing-collect.invoice.created.invoice_sync", invoice_sync)
            
            response = invoice_external_repository.insert(invoice_sync)
            
            logger.info(f"Invoice created in external repository", response)
            
            return Ok('Invoice created successfully')
    except Exception as e:
        logger.error(f"Unexpected error: {str(e)}")
        return Err(f"Unexpected error: {str(e)}")
