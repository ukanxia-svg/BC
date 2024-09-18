import logging
from sqlalchemy.exc import IntegrityError
import pendulum
from datetime import date, datetime, timedelta
from decimal import Decimal
from uuid_extensions import uuid7
from domain.entities.addendas.addendas import (
    RegistersAddendasDetails,
    RegistersAddendasHeaders,
)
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
from domain.entities.contracts.balances_contracts import balances_contracts
from domain.entities.filter import FilterContract
from domain.repositories.addendas.addendas import RegisterAddendasRepository
from domain.repositories.catalogs.cat_object import CatObjectRepository
from domain.repositories.catalogs.cat_tax_repository import CatTaxesRepository
from domain.repositories.customer.customers import CustomerRepository
from domain.repositories.electronic_postmark.electronic_postmark import (
    ElectronicPostmarkRepository,
)
from domain.repositories.flat_fees.flat_fee import FlatFeeRepository
from domain.repositories.invoice.invoice_repository import InvoiceRepository
from domain.repositories.cfdis.cfdis import CFDIRepository
from domain.repositories.not_air_sales.not_air_sales import NotAirSalesRepository
from domain.repositories.Contract.contract import ContractRepository
from domain.repositories.invoice.invoice_repository import InvoiceExternalsData
from domain.utils.constants import ErrorCode, Subsidiaries
from result import Ok, Err
from domain.utils.constants import TZ
from domain.utils.business_constants import Business_constants
from domain.entities.invoice.invoice_classification import InvoiceClassification
from domain.utils.constants import TZ
from domain.utils.data_sanitization_utils import deep_type_to_string, sanatize_data
from domain.utils.replace_to_str import replace_to_str
from domain.utils.response_message import ErrorMessage
from domain.utils.status_enums import DocumentTypes, Facturas, FlatFee
from domain.utils.validate_json import validate_json
from domain.utils.validation_data import (
    validation_data,
    validate_cuenta_terceros,
    validate_invoice_classification,
)
from infrastructure.session_manager import SessionManager

from domain.repositories.catalogs.cat_sansa_rates_repository import (
    CatSansaRatesRepository,
)
from domain.entities.invoice.invoices import Invoices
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
)
from domain.utils.status_proxy import StatusProxy
from domain.utils.status_enums import Generico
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
)

from domain.utils.data_sanitization_utils import deep_type_to_string
from domain.utils.response_message import ErrorMessage, OkMessage
from infrastructure.no_sql_session import NoSQLSessionManager
from domain.repositories.mongo.mongo_manager import MongoDBClient
from domain.repositories.mongo.mongo_parce_uuid import is_valid_uuid
from datetime import datetime
from bson.binary import Binary
from domain.utils.constants import SCHEMA_BILLING
import uuid

USER_ACTIONS = "SEAL"

logger = logging.getLogger(__name__)

@register_action("billing-collect.invoice.create.in")
def invoice_created(data, context):
    process_invoice_data(data, context)


def process_invoice_data(data, context):
    results = []
    try:
        if not validate_json(data):
            raise ValueError("JSON inválido: contiene campos vacíos o nulos")

        email = context.get("email")

        with SessionManager() as session_manager:
            repository = InvoiceRepository(Invoices, session_manager)
            register_addendas_repository = RegisterAddendasRepository(session_manager)
            customer_repository = CustomerRepository(session_manager)
            electronic_postmark_repository = ElectronicPostmarkRepository(session_manager)

            for global_invoice in data.get("invoice", []):
                try:
                    # Creación de los objetos de la factura y sus detalles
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

                    amount_retained = 0
                    type_retained = None
                    subtotal = Decimal(0.0)
                    discount_total = Decimal(0.0)
                    iva_total = Decimal(0.0)
                    retained_discount = Decimal(0.0)

                    # Calcular crédito y bloqueo para el cliente
                    credit_days = customer_repository.get_credit_days(
                        global_invoice["invoice_fixed_data"]["customer_id"],
                        global_invoice["subsidiary_id"],
                    )
                    blocking_days = customer_repository.get_customer_blocking_date(
                        global_invoice["invoice_fixed_data"]["customer_id"],
                        global_invoice["subsidiary_id"],
                    )
                    blocking_days = blocking_days[0] + blocking_days[2] if blocking_days[1] else blocking_days[0]

                    tasa_iva = float(global_invoice.get("tax_number", 0))
                    invoice_calculated_iva_witheld = Decimal(0.0)
                    invoice_calculated_iva_ieps = Decimal(0.0)

                    # Retenciones
                    import_retained = global_invoice.get("import_retained")
                    if import_retained:
                        amount_retained = float(import_retained.get("amount_retained", 0))
                        type_retained = import_retained.get("type_retained", "fixed")
                        retained_discount = import_retained_calculations(
                            amount_retained, type_retained, subtotal
                        )
                        subtotal -= Decimal(retained_discount)

                    # Procesar detalles de la factura
                    if data_invoice_details:
                        result = invoices_details_insert(
                            data_invoice_details,
                            email,
                            data_invoice.invoice_id,
                            tasa_iva,
                            exchange_rate,
                            repository
                        )
                        if isinstance(result, Err):
                            raise Exception(result.value)

                        # Cálculos de IVA y subtotal tras insertar detalles
                        for details in data_invoice_details:
                            detail_quantity = details.get("quantity", "0") or "0"
                            detail_unit_price = details.get("unit_price", "0") or "0"
                            detail_discount = replace_none(details.get("discount", "0"), "0")

                            iva_amount_withheld = details.get("iva_amount_withheld", "0") or "0"
                            detail_tasa_iva_witheld = replace_none(iva_amount_withheld, "0")

                            ieps_amount = details.get("ieps_amount", "0") or "0"
                            detail_tasa_iva_ieps = replace_none(ieps_amount, "0")

                            detail_subtotal = Decimal(detail_quantity) * Decimal(detail_unit_price)
                            detail_calculated_iva_witheld = Decimal(detail_tasa_iva_witheld) * Decimal(detail_subtotal)
                            detail_calculated_iva_ieps = Decimal(detail_tasa_iva_ieps) * Decimal(detail_subtotal)

                            invoice_calculated_iva_witheld += detail_calculated_iva_witheld
                            invoice_calculated_iva_ieps += detail_calculated_iva_ieps
                            subtotal += Decimal(detail_subtotal)
                            discount_total += Decimal(detail_discount)

                    # Calcular IVA y totales
                    iva_total = float(subtotal) * tasa_iva
                    total = ((float(iva_total) + float(subtotal)) - float(discount_total)) - float(invoice_calculated_iva_witheld) + float(invoice_calculated_iva_ieps)

                    data_invoice.subtotal = str(float(subtotal))
                    data_invoice.total = str(float(total))
                    data_invoice.iva_amount = str(float(iva_total))
                    data_invoice.discount = discount_total
                    data_invoice.iva_amount_withheld = invoice_calculated_iva_witheld
                    data_invoice.ieps_amount = invoice_calculated_iva_ieps
                    data_invoice.amount_retained = str(float(amount_retained))
                    data_invoice.type_retained = type_retained

                    data_invoice.customer_id = data_invoice_fixed.customer_id
                    data_invoice.date_invoice = pendulum.now(tz=TZ)
                    data_invoice.date_create = pendulum.now(tz=TZ)
                    data_invoice.date_upgrade = pendulum.now(tz=TZ)
                    data_invoice.is_electronic = True
                    data_invoice.created_by = email
                    data_invoice.updated_by = email
                    data_invoice.object_status_id = Facturas.EN_TRANSITO.value
                    data_invoice.date_maturity = data_invoice.date_invoice + timedelta(days=int(credit_days))
                    data_invoice.date_block_customer = data_invoice.date_invoice + timedelta(days=int(blocking_days))

                    # Insertar la factura en el repositorio
                    repository.insert(data_invoice)

                    # Procesar contratos relacionados
                    if global_invoice.get("contracts"):
                        process_contracts(global_invoice, session_manager)

                    # Procesar relaciones CFDI
                    if global_invoice.get("related_cfdis"):
                        process_related_cfdis(global_invoice, email, repository,session_manager)

                    # Insertar datos fijos de la factura
                    data_invoice_fixed.created_by = email
                    data_invoice_fixed.updated_by = email
                    data_invoice_fixed.invoice_id = data_invoice.invoice_id
                    repository.insert(data_invoice_fixed)

                    # Procesar público general si aplica
                    if data_invoice_fixed.rfc == Business_constants.RFC_GENERAL_PUBLIC and general_public_info:
                        data_general_public = GeneralPublic(**general_public_info)
                        data_general_public.document_id = data_invoice.invoice_id
                        data_general_public.object_status_id=replace_none(data_general_public.object_status_id,None)
                        data_general_public.created_by = email
                        data_general_public.short_name=data_invoice_fixed.short_name
                        repository.insert(data_general_public)

                    # Insertar clasificación de la factura
                    if data_invoice_classification:
                        invoice_classification_insert(data_invoice_classification, data_invoice.invoice_id, repository)

                    # Facturación local si aplica
                    if global_invoice.get("subsidiary_id") != Subsidiaries.NACIONAL.value:
                        local_billing(session_manager, global_invoice)

                    # Procesar addendas
                    process_register_addendas(global_invoice, register_addendas_repository)

                    # Crear datos para el rastreo
                    tracking = create_data_set_send(
                        global_invoice,
                        data_invoice,
                        data_invoice_details,
                        data_invoice_fixed,
                        general_public_info,
                        repository,
                        electronic_postmark_repository,
                    )
                    results.append(f"Invoice created successfully: {str(tracking)}")

                except Exception as e:
                    logger.error(f"Error processing invoice: {str(e)}")
                    results.append(f"Error processing invoice: {str(e)}")

    except Exception as e:
        logger.error(f"Error processing invoice data: {str(e)}")
        return Err(f"Error processing invoice data: {str(e)}")

    return Ok(results)


def process_contracts(global_invoice, session_manager):
    """ Procesa los contratos relacionados con la factura """
    contract_repository = ContractRepository(session_manager)

    for contract_data in global_invoice.get("contracts", []):
        try:
            contract_invoice_id = contract_data.get("contract_invoice_id")
            invoice_id = contract_data.get("invoice_id")
            contract_id = contract_data.get("contract_id")
            amount_to_bill = contract_data.get("amount_to_bill")
            percentage = contract_data.get("percentage")
            contract_total_related = contract_data.get("total_amount")
            contract_subtotal_related = amount_to_bill
            object_status_id = replace_none(contract_data.get("object_status_id", None),None)

            # Validar el saldo del contrato antes de proceder
            available_to_bill, failed_contract_name = validate_balance_contract(
                contract_id, amount_to_bill, session_manager
            )

            if not available_to_bill:
                raise Exception(f"{ErrorCode.CONTRACT_BALANCE_ERROR.value} {failed_contract_name}")

            # Actualizar el balance del contrato
            contract_repository.update_invoiced_amount_balance_contract(
                contract_id, amount_to_bill
            )

            # Calcular IVA para el contrato
            tasa_iva = float(global_invoice.get("tax_number", 0))
            iva = float(contract_subtotal_related) * tasa_iva
            contract_total_related = float(iva) + float(contract_subtotal_related)

            # Crear objeto de contrato de factura (ContractsInvoice)
            contract_invoice = ContractsInvoice(
                contract_invoice_id=contract_invoice_id,
                invoice_id=invoice_id,
                contract_id=contract_id,
                amount_to_bill=amount_to_bill,
                percentage=percentage,
                total_amount=contract_total_related,
                subtotal_amount=contract_subtotal_related,
                object_status_id=object_status_id,

            )

            # Insertar contrato relacionado con la factura
            contract_repository.contract_invoice_add(contract_invoice)

        except Exception as e:
            logger.error(f"Error processing contract {contract_data.get('contract_id')}: {str(e)}")
            raise Exception(f"Error processing contract: {str(e)}")


def process_related_cfdis(global_invoice, email, repository,session_manager):
    """ Procesa los CFDIs relacionados con la factura """
    cfdi_repository = CFDIRepository(session_manager)

    for relationship in global_invoice.get("related_cfdis", []):
        relationship["object_status_id"] = Generico.ACTIVO.value
        relationship["created_by"] = email

        related_cfdi = CfdisRelationship(**relationship)
        cfdi_repository.cfdi_add_relationship(related_cfdi)


def process_register_addendas(global_invoice, register_addendas_repository):
    """ Procesa las addendas asociadas con la factura """
    # Procesar encabezados de addendas
    if global_invoice.get("registers_addendas_headers"):
        for register_header in global_invoice.get("registers_addendas_headers", []):
            addenda_header = RegistersAddendasHeaders(**register_header)
            register_addendas_repository.add_header_register(addenda_header)

    # Procesar detalles de addendas
    if global_invoice.get("registers_addendas_details"):
        for register_detail in global_invoice.get("registers_addendas_details", []):
            addenda_detail = RegistersAddendasDetails(**register_detail)
            register_addendas_repository.add_details_register(addenda_detail)




def validate_balance_contract(value, amount_to_bill, pSession_manager, field_name='contract_id'):
    has_balance = False
    data_balance_repository = ContractRepository(pSession_manager)

    if field_name != 'contract_id':
        contract_id = data_balance_repository.search_contract_id(field_name, value)
        if contract_id is None:
            raise ValueError(f"No se encontró ningún contrato con {field_name} = {value}")
        print("Contract ID encontrado:", contract_id)
    else:
        contract_id = value

    data_balance = data_balance_repository.get_contract_invoiced_amount('contract_id', contract_id)

    if data_balance:
        for data_balance_item in data_balance:
            contract_name = data_balance_item.get("contract_name")
            contract_amount = data_balance_item.get("contract_amount")
            invoiced_amount = data_balance_item.get("invoiced_amount")
            overbill_authorization = data_balance_item.get("overbill_authorization")
            overbill_ammount = data_balance_item.get("overbill_amount")

    if overbill_authorization is True:
        available_amount = float(contract_amount) - float(invoiced_amount)
        total_available_amount = float(available_amount) + float(overbill_ammount)
        if float(total_available_amount) >= float(amount_to_bill):
            has_balance = True

    else:
        available_amount = float(contract_amount) - float(invoiced_amount)
        if float(amount_to_bill) <= float(available_amount):
            has_balance = True

    return has_balance, contract_name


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
):
    try:

        fixed_data_set = FixedData(
            estado=replace_none(data_invoice_fixed.state, ""),
            codigo_postal=data_invoice_fixed.cp,
            calle=data_invoice_fixed.street,
            localidad=data_invoice_fixed.locality,
            municipio=data_invoice_fixed.borough,
            numero_interior=replace_none(data_invoice_fixed.indoor_number),
            numero_exterior=data_invoice_fixed.outdoor_number,
            pais=replace_none(data_invoice_fixed.country, ""),
            regimen_fiscal=data.get("invoice_fixed_data").get("regimen_fiscal_value"),
            usocfdi_sat=data.get("invoice_fixed_data").get("usocfdi_sat"),
            name=data_invoice_fixed.name,
            rfc=data_invoice_fixed.rfc,
            short_name=data_invoice_fixed.short_name,
        )

        header_set = Header(
            total=replace_none(str(round(float(data_invoice.total), 2)), ""),
            subtotal=replace_none(str(round(float(data_invoice.subtotal), 2)), ""),
            tipo_cambio=replace_none(data_invoice.exchange_rate, ""),
            observaciones=replace_none(data_invoice.observations, ""),
            moneda=replace_none(data.get("moneda_value"), ""),
            iva=replace_none(str(round(float(data_invoice.iva_amount), 2)), ""),
            sociedad="",
            ivapct=replace_none(str(float(data.get("tax_value"))), ""),
            descuento=replace_none(str(data_invoice.discount), ""),
            forma_pago=replace_none(data.get("forma_pago_value"), ""),
            metodo_pago=replace_none(data.get("metodo_pago_value"), ""),
            id_direccion_emision="",
            regimen_fiscal_emisor=replace_none(
                data.get("regimen_fiscal_emisor_value"), ""
            ),
            lugar_expedicion=replace_none(data.get("zip_code"), ""),
            num_cta_pago="",
            ri=replace_none(data.get("regimen_fiscal_emisor_value"), ""),
            residencia_fiscal=replace_none(data_invoice_fixed.country, ""),
            id_externo=replace_none(data_invoice_fixed.cie_sap, ""),
            total_retenidos=replace_none(
                str(round(float(data_invoice.iva_amount_withheld), 2)), ""
            ),
            total_traslados=replace_none(data_invoice.iva_amount, ""),
            incluir_domicilio_pdf=replace_none(data.get("show_address_pdf"), ""),
            fixed_data=fixed_data_set,
            retencion=[],
            traslado=[],
            related_cfdi=[],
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

        for details in data_invoice_details:
            cuenta_tercero_set = {}
            body = {}
            traslado_ieps_body = {}
            traslado_concepto_body_set = []
            retencion_body = Retencion()
            decimals = int(replace_none(details.get("decimals"), "4"))

            if details.get("ieps_amount"):
                if float(details.get("ieps_amount")) > 0:
                    ieps_arr_details.append(details.get("ieps_amount"))
                    importe_ieps = float(
                        float(details.get("ieps_amount"))
                        * (
                                float(details.get("quantity"))
                                * float(details.get("unit_price"))
                        )
                    )
                    traslado_ieps_body = Traslado(
                        tasa_cuota=str(
                            round(float(details.get("ieps_amount")), decimals)
                        ),
                        base=str(
                            round(
                                float(
                                    float(
                                        float(details.get("quantity"))
                                        * float(details.get("unit_price"))
                                    )
                                    - importe_ieps
                                ),
                                decimals,
                            )
                        ),
                        importe=str(round(float(importe_ieps), decimals)),
                        factor="Tasa",
                        impuesto="003",
                        codigo_multiple="TrasladoConcepto",
                    )
                    ieps_to_head = True
                    traslado_concepto_body_set.append(traslado_ieps_body)

            traslado_body = Traslado(
                tasa_cuota=str(round(float(header_set.ivapct), decimals)),
                base=str(
                    round(
                        float(
                            float(details.get("quantity"))
                            * float(details.get("unit_price"))
                        ),
                        decimals,
                    )
                ),
                importe=str(
                    round(
                        float(
                            float(header_set.ivapct)
                            * (
                                    float(details.get("quantity"))
                                    * float(details.get("unit_price"))
                            )
                        ),
                        decimals,
                    )
                ),
                factor="Tasa",
                impuesto="002",
                codigo_multiple="TrasladoConcepto",
            )
            traslado_concepto_body_set.append(traslado_body)

            body = Body(
                objeto_impuesto=replace_none(details.get("objeto_impuesto"), ""),
                comentario=replace_none(details.get("description"), ""),
                cuenta_predial=replace_none(details.get("cuenta_predial_numero"), ''),
                cantidad=replace_none(details.get("quantity"), ""),
                concepto=replace_none(details.get("description"), ""),
                importe=str(
                    float(details.get("quantity")) * float(details.get("unit_price"))
                ),
                precio_unitario=replace_none(details.get("unit_price"), ""),
                unidad_medida_m_u=replace_none(details.get("unidad_medida_m_u"), ""),
                producto_servicio=replace_none(
                    details.get("producto_servicio_value"), ""
                ),
                unidad_medida=replace_none(details.get("clave_unidad_value"), ""),
                descripcion=replace_none(details.get("description"), ""),
                descuento=replace_none(details.get("discount"), ""),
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
                        rfc=a_cuenta_tercero.get("rfc"),
                        name=a_cuenta_tercero.get("name"),
                        cp=a_cuenta_tercero.get("cp"),
                        address=a_cuenta_tercero.get("address"),
                        regimen_fiscal=a_cuenta_tercero.get("cat_regimenfiscal_sat_id"),
                    )
                    body.cuenta_terceros = cuenta_tercero_set
                    print("Cuenta de terceros valida:", cuenta_tercero_set)
            print("Cuenta de terceros:", a_cuenta_tercero)

            if details.get("iva_amount_withheld"):
                if float(replace_none(details.get("iva_amount_withheld"), "0")) > 0:
                    retencion_arr_details.append(details.get("iva_amount_withheld"))
                    retencion_body = Retencion(
                        tasa_cuota=str(details.get("iva_amount_withheld")),
                        base=str(
                            float(
                                float(details.get("quantity"))
                                * float(details.get("unit_price"))
                            )
                        ),
                        importe=str(
                            float(
                                float(details.get("quantity"))
                                * float(details.get("unit_price"))
                            )
                            * float(details.get("iva_amount_withheld"))
                        ),
                        codigo_multiple="RetencionConcepto",
                        factor="Tasa",
                        impuesto="002",
                    )
                    whitheld_to_head = True
                    body.retencion.append(retencion_body)

            renglon += 1
            body_set.append(body)

        traslado_header_set = Traslado(
            tasa_cuota=str(float(header_set.ivapct)),
            base=str(round(float(data_invoice.subtotal), 2)),
            importe=str(round(float(data_invoice.iva_amount), 2)),
            factor="Tasa",
            impuesto="002",
            codigo_multiple="TrasladoConcepto",
        )
        header_set.traslado.append(traslado_header_set)

        if ieps_to_head:
            ieps_arr_details = list(set(ieps_arr_details))
            for traslado_ieps in ieps_arr_details:
                traslado_header_set = Traslado(
                    tasa_cuota=str(traslado_ieps),
                    base=str(round(float(data_invoice.subtotal), 2)),
                    importe=str(round(float(data_invoice.iva_amount), 2)),
                    factor="Tasa",
                    impuesto="003",
                    codigo_multiple="TrasladoConcepto",
                )
                header_set.traslado.append(traslado_header_set)

        if whitheld_to_head:
            retencion_arr_details = list(set(retencion_arr_details))
            for retencion_whitheld in retencion_arr_details:
                retencion_header_set = Traslado(
                    tasa_cuota=str(retencion_whitheld),
                    base=str(round(float(data_invoice.subtotal), 2)),
                    importe=str(round(float(data_invoice.iva_amount_withheld), 2)),
                    factor="Tasa",
                    impuesto="002",
                    codigo_multiple="TrasladoConcepto",
                )
                header_set.retencion.append(retencion_header_set)

        if data.get("related_cfdis"):
            try:
                for relationship in data.get("related_cfdis"):
                    relations = RelatedCFDI(
                        relation_type=str(relationship.get("clave_tipo_relacion_sat")),
                        uuid_postmark=str(relationship.get("uuid_postmark_related")),
                    )
                    header_set.related_cfdi.append(relations)
            except:
                logger.error(f"{str(e)}")
                return Err(f"Unexpected error: {str(e)}")

        if data.get("registers_addendas_headers"):
            for addenda_head in data.get("registers_addendas_headers"):
                addenda_to_head = AddendaValue(
                    key=str(addenda_head.get("pac_name")),
                    value=str(addenda_head.get("addenda_control_value")),
                )
                header_set.addenda_header.append(addenda_to_head)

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
        print("------------------------")
        logger.info(f"{deep_type_to_string(xml_set.model_dump())}")
        print("------------------------")

        DOMAIN_EVENTS["billing-collect.invoice.create.in"][0]["data"] = (
            deep_type_to_string(xml_set.model_dump())
        )
        return electronic_next_val

    except Exception as e:
        logger.error(f"Unexpected error: {str(e)}")
        return Err(f"Unexpected error: {str(e)}")


def import_retained_calculations(amount_retained, type_retained, subtotal):
    if type_retained == "Millar":
        percentage_value = amount_retained / 100
        return 1000 * percentage_value
    elif type_retained == "Porcentaje":
        return (amount_retained / 100) * subtotal
    return 0


def flight_plane_create(
        data, email, invoice_id, detail: InvoiceDetails, iva, exchange_rate, repository
):
    data_flight_plan = FlightPlan(**data)
    cat_sansa_rate_id = data.get("cat_sansa_rate_id")

    with SessionManager() as session_manager:
        cat_sansa_rates_repository = CatSansaRatesRepository(
            CatSansaRates, session_manager
        )
        data_cat_sansa_rates = cat_sansa_rates_repository.get_cat_sansa_rate_by_id(
            cat_sansa_rate_id
        )

        # SE OBTIENEN LOS VALORES
        fact_flight_date = data_flight_plan.flight_date
        fact_arrival_hour = datetime.strptime(
            fact_flight_date + " " + data_flight_plan.arrival_hour, "%d-%m-%Y %H:%M"
        )
        fact_checkin_hour = datetime.strptime(
            fact_flight_date + " " + data_flight_plan.checkin_hour, "%d-%m-%Y %H:%M"
        )
        hour_rate = int(data_cat_sansa_rates.flight_hour)
        fact_await_time = datetime.strptime(data_flight_plan.await_time, "%H:%M").time()

        fact_await_time_minuts = fact_await_time.hour * 60 + fact_await_time.minute

        fact_hour_delay = int(data_cat_sansa_rates.hour_delay)
        fact_baggage_kg = int(data_flight_plan.baggage_kg)
        fact_weight = int(data_cat_sansa_rates.weight)
        fact_baggage_pieces = int(data_flight_plan.baggage_pieces)
        fact_luggage = int(data_cat_sansa_rates.luggage)
        fact_overnight = int(data_flight_plan.overnight)
        fact_rate_overnight = int(data_cat_sansa_rates.overnight)
        fact_discount = data_cat_sansa_rates.discount
        exchange_rate = float(exchange_rate)

        # HACIENDO LOS CALCULOS
        total_minuts = hour_rate / 60
        if fact_arrival_hour < fact_checkin_hour:
            fact_arrival_hour += timedelta(days=1)

        fact_diferencia = fact_arrival_hour - fact_checkin_hour
        fact_diferencia_minutes = fact_diferencia.total_seconds() / 60

        sum_total_minuts = fact_diferencia_minutes + fact_await_time_minuts
        amount_minuts_flight = fact_diferencia_minutes * total_minuts
        amount_await_minutes = fact_await_time_minuts * fact_hour_delay
        amount_baggage_kg = fact_baggage_kg * fact_weight
        amount_overnight = fact_overnight * fact_rate_overnight
        amount_luggage = fact_baggage_pieces * fact_luggage
        amount_subtotal = (
                                  amount_minuts_flight
                                  + amount_await_minutes
                                  + amount_baggage_kg
                                  + amount_luggage
                                  + amount_overnight
                          ) - float(fact_discount)
        amount_iva = amount_subtotal * 0.16
        amount_total = (amount_subtotal + amount_iva) * exchange_rate

        try:
            # FLIGHT PLAN
            data_flight_plan.flight_plan_id = uuid7()
            data_flight_plan.invoice_id = invoice_id
            data_flight_plan.invoice_detail_id = detail.invoice_detail_id
            detail.subtotal = amount_subtotal
            detail.total = amount_total
            amount_iva = iva
            data_flight_plan.created_by = email
            data_flight_plan.updated_by = email
            repository.insert(data_flight_plan)

            return Ok("Flight Plan created successful")
        except Exception as e:
            return Err(ErrorCode.EVENT_NOT_FOUND.value)


def invoices_details_insert(
        data, email, invoice_id, tasa_iva, exchange_rate, repository
):
    try:

        for details in data:

            quantity = details.get("quantity")
            unit_price = details.get("unit_price")
            discount = float(details.get("discount"))
            subtotal = float(quantity) * float(unit_price)
            iva = float(subtotal) * float(tasa_iva)
            tasa_iva_witheld = float(details.get("iva_amount_withheld") or 0)
            tasa_iva_ieps = float(details.get("ieps_amount") or 0)
            iva_ieps = float(subtotal) * float(tasa_iva_ieps)
            iva_witheld = float(tasa_iva_witheld) * float(subtotal)
            total = (
                            ((float(subtotal) + float(iva)) - discount) - iva_witheld
                    ) + iva_ieps
            invoice_detail_id = details.get("invoice_detail_id")

            detail = InvoiceDetails(
                created_by=email,
                updated_by=email,
                invoice_id=invoice_id,
                invoice_detail_id=invoice_detail_id,
                numero_identificacion=1,
                quantity=quantity,
                unit_price=unit_price,
                subtotal=subtotal,
                total=total,
                cat_claveunidad_sat_id=details.get("cat_claveunidad_sat_id"),
                cat_producto_servicio_id=details.get("cat_producto_servicio_id"),
                description=details.get("description"),
                cuenta_predial_numero=replace_none(details.get("cuenta_predial_numero"), None),
                objeto_impuesto=details.get("objeto_impuesto"),
                discount=discount,
                iva_amount=iva,
                iva_amount_withheld=iva_witheld,
                withheld_iva_cat_taxes_id=replace_none(details.get("withheld_iva_cat_taxes_id", None), None),
                ieps_amount=iva_ieps,
                ieps_cat_taxes_id=replace_none(details.get("ieps_cat_taxes_id", None), None),
            )
            repository.insert(detail)
            if details.get("flight_plan"):
                flight_plane_create(
                    details.get("flight_plan"),
                    email,
                    invoice_id,
                    detail,
                    iva,
                    exchange_rate,
                    repository,
                )

            a_cuenta_terceros = details.get("invoice_cuenta_terceros")

            if a_cuenta_terceros:
                invoice_cuenta_terceros(
                    a_cuenta_terceros, invoice_id, detail.invoice_detail_id, repository
                )
        return Ok(True)
    except Exception as e:
        return Err(f"Unexpected error: {str(e)}")


def invoice_classification_insert(data, invoice_id, repository):
    try:
        if validate_invoice_classification(data):
            data.invoice_id = invoice_id
            data.created_by = USER_ACTIONS
            data.updated_by = USER_ACTIONS
            data.object_status_id=None#??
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
            results = repository.get_invoice_detail_by_invoice_id(invoice_id)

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
                filter.get("date_invoice_init")
                and filter.get("date_invoice_end")
                and filter.get("customer_id")
                and filter.get("company_id")
                and filter.get("subsidiary_id")
        ):
            return Err(ErrorCode.MISSING_ARGUMENTS.value)

        filter["date_invoice_init"] = datetime.strptime(
            filter["date_invoice_init"], "%d/%m/%Y"
        ).date()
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
            mongo_client = MongoDBClient(session_manager.db)
            invoice_external_repository = InvoiceExternalsData(mongo_client)

            invoice_external_repository.add_invoice_externals_data(
                "consolidated_invoices", consolidated_data
            )

            return Ok(OkMessage.SUCCESS.value)

    except ValueError as e:
        logger.error(f"ValueError in invoice_external_created: {str(e)}")
        return Err(ErrorMessage.INVALID_DATA.value)
