from decimal import Decimal, ROUND_DOWN, ROUND_HALF_UP
import json
from sqlalchemy.orm import aliased
from sqlalchemy import func, select
from venv import logger
from sqlmodel import select, text
from sqlalchemy.orm import aliased
from domain.entities.catalogs.cat_formapago_sat import CatFormaPagoSat
from domain.entities.catalogs.cat_moneda_sat import CatMonedaSat
from domain.entities.catalogs.cat_status import CatStatus
from domain.entities.catalogs.cat_taxes import CatTaxes
from domain.entities.catalogs.subsidiary_companies import SubsidiaryCompanies
from domain.entities.catalogs.object_status import ObjectStatus
from domain.entities.catalogs.cat_status import CatStatus
from domain.entities.catalogs.subsidiary_companies import SubsidiaryCompanies
from domain.entities.catalogs.cat_banking_institutions import CatBankingInstitution
from domain.entities.companies.subsidiary import Subsidiaries
from domain.entities.customers.customers import Customers
from domain.entities.invoice.electronic_postmark import ElectronicPostmark
from domain.entities.invoice.invoice_fix_data import InvoiceFixData
from domain.entities.payments.payments import Payment
from domain.entities.invoice.invoices import Invoices as Invoice
from domain.entities.companies.company import Company
from domain.entities.models import PaymentInvoice
from domain.entities.payments.bank_deposit import BankDeposit
from domain.entities.catalogs.cat_metodopago_sat import CatMetodoPagoSat
from datetime import datetime
import logging
from domain.utils.constants import TZ, CatTipoRelacionSat
from domain.utils.status_enums import Facturas, Generico
from uuid_extensions import uuid7
import pendulum
import random
from domain.entities.payments.payment_supplement import PaymentSupplement
from domain.entities.payments.payment_supplement_data_banking import PaymentSupplementDataBanking
from domain.entities.payments.payment_supplement_docto_rel import PaymentSupplementDoctoRel
from domain.entities.payments.payment_supplement_fixed_data import PaymentSupplementFixedData
from domain.entities.payments.payment_supplement_group import PaymentSupplementGroup
from domain.entities.payments.payment_supplement_taxes import PaymentSupplementTaxes
from domain.entities.payments.payment_supplement_total_taxes import PaymentSupplementTotalTaxes
from domain.entities.payments.payment_supplement_complement import PaymentSupplementComplement
from domain.utils.status_enums import PaymentSupplementStatus
from domain.utils.constants import CatDocumentTypes, SCHEMA_BILLING, PAYMENT_SUPPLEMENT_COMPLEMENT_COUNTER, PAYMENT_SUPPLEMENT_GROUP_COUNTER, SEQ_ELECTRONIC_POSTMARK
from domain.entities.credit.credit import CfdisRelationship
from domain.entities.catalogs.cat_series import CatSeries
from domain.entities.companies.company import CompanyNames
from domain.entities.customers.customer_names import CustomerNames
from domain.entities.customers.customer_address import CustomerAddress
from domain.entities.catalogs.cat_invoices_outer_id import CatInvoicesOuterId
from domain.utils.constants import CatTaxesIds
from domain.utils.data_sanitization_utils import deep_type_to_string
from domain.entities.companies.company import CompanyNamesRegimen
from domain.entities.catalogs.cat_regimenfiscal_sat import CatRegimenfiscalSat
from domain.entities.customers.customer_names_preference import CustomerNamesPreferences
from domain.entities.customers.customer_name_regimenfiscal import CustomerNameRegimenFiscal
from domain.utils.constants import CatMetodoPagoSatIds
from domain.utils.validatium.src.handle_flag import handle_flag
from application.events_manager import DOMAIN_EVENTS
from domain.utils.constants import Features
from domain.entities.credit.credit import CreditNoteInvoice
from domain.entities.customers.customers import CustomerAccounts
from domain.entities.catalogs.cat_zips import CatZips
from domain.utils.constants import OkCode, FormatStrings
from domain.repositories.payment_supplement.utils import PaymentSupplementError, ensure_instance_or_exception, apply_filter
from infrastructure.repositories.sequences.secuence_repository import SequenceRepository
import re
from domain.repositories.integration.payment_receipt import PaymentReceiptRepository
from domain.entities.integration.payment_receipt import PaymentReceipt

def precise_round(value, *args, **kwargs):
    if not value:
        return value
    decimal_value = Decimal(str(value))
    fourth_decimal_digit = int((decimal_value * 10000) % 10)
    if fourth_decimal_digit >= 5:
        return Decimal(decimal_value.quantize(Decimal('0.001'), rounding=ROUND_HALF_UP)) # 45.4565 -> 45.457
    else:
        return Decimal(decimal_value.quantize(Decimal('0.001'), rounding=ROUND_DOWN)) # 45.4564 -> 45.456

def format_decimal(value):
    if value is None:
        return None
    try:
        str_value = str(value)
        if '.' in str_value:
            integer_part, decimal_part = str_value.split('.', 1)
            if decimal_part.lstrip('0') == '':
                return integer_part
            else:
                return str_value
        return str_value
    except Exception as e:
        logger.error(f"Error format_decimal: {str(e)}")
        return value

def sanitize_alphanumeric(value):
    if value is None:
        return None
    return re.sub(r'[^a-zA-Z0-9]', '', str(value))

def if_not_none_return_number(strNum):
    if strNum is None:
        return None
    try:
        return float(strNum)
    except ValueError:
        return None

def format_data_banking(formValues, oldPaymentSupplementDataBanking, newCatBankingInstitution, email):
    will_use_form_values = formValues.get("cadena_pago", False)
    if will_use_form_values:
        return PaymentSupplementDataBanking(
            payment_supplement_data_banking_id=uuid7(),
            cat_banking_institution_id=formValues.get("banco", None),
            pago_rfc_emisor_cta_ord=newCatBankingInstitution.rfc if newCatBankingInstitution else None,
            pago_nom_banco_ord_ext=newCatBankingInstitution.short_name if newCatBankingInstitution else None,
            pago_cta_ordenante=oldPaymentSupplementDataBanking.pago_cta_ordenante if oldPaymentSupplementDataBanking else None,
            pago_rfc_emisor_cta_ben=None,
            pago_cta_beneficiario=formValues.get("cuenta", None),
            pago_tipo_cad_pago="01",
            pago_cert_pago=formValues.get("certificado", None),
            pago_cad_pago=formValues.get("cadena", None),
            pago_sello_pago=formValues.get("sello", None),
            created_by=email,
            created_at=pendulum.now(TZ),
        )
    return PaymentSupplementDataBanking(
        payment_supplement_data_banking_id=uuid7(),
        cat_banking_institution_id=oldPaymentSupplementDataBanking.cat_banking_institution_id,
        pago_rfc_emisor_cta_ord=oldPaymentSupplementDataBanking.pago_rfc_emisor_cta_ord,
        pago_nom_banco_ord_ext=oldPaymentSupplementDataBanking.pago_nom_banco_ord_ext,
        pago_cta_ordenante=oldPaymentSupplementDataBanking.pago_cta_ordenante,
        pago_rfc_emisor_cta_ben=oldPaymentSupplementDataBanking.pago_rfc_emisor_cta_ben,
        pago_cta_beneficiario=oldPaymentSupplementDataBanking.pago_cta_beneficiario,
        pago_tipo_cad_pago=oldPaymentSupplementDataBanking.pago_tipo_cad_pago,
        pago_cert_pago=oldPaymentSupplementDataBanking.pago_cert_pago,
        pago_cad_pago=oldPaymentSupplementDataBanking.pago_cad_pago,
        pago_sello_pago=oldPaymentSupplementDataBanking.pago_sello_pago,
        created_by=email,
        created_at=pendulum.now(TZ),
    )

def format_total_taxes(PaymentSupplementTotalTaxesInstance):
    if not PaymentSupplementTotalTaxesInstance:
        return PaymentSupplementTotalTaxesInstance
    dict_instance = PaymentSupplementTotalTaxesInstance.model_dump(mode="json")
    dict_instance["total_base_iva_exento"]=precise_round(PaymentSupplementTotalTaxesInstance.total_base_iva_exento)
    dict_instance["total_impuesto_iva_cero"]=precise_round(PaymentSupplementTotalTaxesInstance.total_impuesto_iva_cero)
    dict_instance["total_base_iva_cero"]=precise_round(PaymentSupplementTotalTaxesInstance.total_base_iva_cero)
    dict_instance["total_impuesto_iva_8"]=precise_round(PaymentSupplementTotalTaxesInstance.total_impuesto_iva_8)
    dict_instance["total_base_iva_8"]=precise_round(PaymentSupplementTotalTaxesInstance.total_base_iva_8)
    dict_instance["total_impuesto_iva_16"]=precise_round(PaymentSupplementTotalTaxesInstance.total_impuesto_iva_16)
    dict_instance["total_base_iva_16"]=precise_round(PaymentSupplementTotalTaxesInstance.total_base_iva_16)
    dict_instance["total_retenciones_ieps"]=precise_round(PaymentSupplementTotalTaxesInstance.total_retenciones_ieps)
    dict_instance["total_retenciones_isr"]=precise_round(PaymentSupplementTotalTaxesInstance.total_retenciones_isr)
    dict_instance["total_retenciones_iva"]=precise_round(PaymentSupplementTotalTaxesInstance.total_retenciones_iva)
    return dict_instance

class PaymentComplementRepository:

    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager
        self.logger = logging.getLogger(__name__)

    def stringify_dict_items(self, data):
        if isinstance(data, dict):
            return {k: self.stringify_dict_items(v) for k, v in data.items()}
        elif isinstance(data, (list, tuple, set)):
            return type(data)(self.stringify_dict_items(item) for item in data)
        else:
            return str(data)

    def get_next_tracking_folio_electronic_postmark(self):
        try:
            seq_repo = SequenceRepository()
            return seq_repo.get_nextval(SEQ_ELECTRONIC_POSTMARK)
        except Exception as e:
            self.logger.error(f"Unexpected error at get.nexval: {str(e)}")
            return None

    def create_payment_supplement_internal(self, payments, customer_id, subsidiary_id, company_id, context, dont_create_supplement_group=False):
        try:
            self.logger.info("REP: Creating payment supplement internally")
            flag = handle_flag(Features.FEATURE_FLAG_CREATE_PAYMENT_SUPPLEMENT.value)
            if not flag:
                raise Exception("REP: Feature flag for create_payment_supplement is disabled") 
            self.logger.info("REP: Feature flag for create_payment_supplement is enabled")
            
            if customer_id is None:
                return {"error": "Customer id not provided"}
            if subsidiary_id is None:
                return {"error": "Subsidiary id not provided"}
            if company_id is None:
                return {"error": "Company id not provided"}
            if payments is None:
                return {"error": "Payments not provided"}
            for payment in payments:
                if payment.get("invoices_ids", None) is None:
                    return {"error": "Invoices ids not provided at one or more payments"}
            
            result = self.create_payment_supplement(
                payments, customer_id, subsidiary_id, company_id, context, 
                dont_create_supplement_group=dont_create_supplement_group
            )
            
            if result.get("error") is not None:
                raise Exception(result["error"])
            
            if not dont_create_supplement_group:
                self.process_domain_events_internal(result, context)
            
            return result
        except Exception as e:
            self.logger.error(f"\nError at create_payment_supplement_internal: {str(e)}\n")
            return {"error": str(e)}

    def process_domain_events_internal(self, result, context):
        try:
            dont_send_to_multipac = result.pop("dont_send_to_multipac", False)
            payment_supplement_id = result.get("payment_supplement", {}).get("payment_supplement_id", None)
            payment_supplement_group = result.get("payment_supplement_group", None)
            
            if not payment_supplement_group:
                self.logger.warning("REP: Payment supplement group not created, will not be sent to multipac")
            
            if not dont_send_to_multipac and payment_supplement_group is not None:
                if context["event"] == "billing-collect.create-payment-supplement.create.in":
                    self.logger.info(OkCode.PAYMENT_SUPPLEMENT_SENT_TO_MULTIPAC_MESSAGE.value)
                    DOMAIN_EVENTS[context["event"]][0]["data"] = result
                    self.update_payment_supplement_to_pending(payment_supplement_id)
                else:
                    domain_events_includes_payment_supplement_event = False
                    index_of_event = -1
                    for i, event in enumerate(DOMAIN_EVENTS[context["event"]]):
                        if event["event"] == "billing-collect.create-payment-supplement.created.out":
                            domain_events_includes_payment_supplement_event = True
                            index_of_event = i
                            break
                    if domain_events_includes_payment_supplement_event:
                        self.logger.info(OkCode.PAYMENT_SUPPLEMENT_SENT_TO_MULTIPAC_MESSAGE.value)
                        DOMAIN_EVENTS[context["event"]][index_of_event]["data"] = result
                        self.update_payment_supplement_to_pending(payment_supplement_id)
                    else:
                        self.logger.info(OkCode.PAYMENT_SUPPLEMENT_SENT_TO_MULTIPAC_MESSAGE.value)
                        DOMAIN_EVENTS[context["event"]].append(
                            {"event": "billing-collect.create-payment-supplement.created.out", "data": result}
                        )
                        self.update_payment_supplement_to_pending(payment_supplement_id)
            
            if dont_send_to_multipac or not payment_supplement_group:
                self.logger.info(f"REP: Payment Supplement with id {payment_supplement_id} will not be sent to multipac")
            else:
                self.logger.info(f"REP: Payment Supplement with id {payment_supplement_id} has been sent to multipac")
        except Exception as e:
            self.logger.error(f"\nError at process_domain_events_internal: {str(e)}\n")

    def get_payments_complement(self, filters):
        try:
            companies = filters.get("companies", None)

            customers = filters.get("customers", None)

            start_date = filters.get("start_date", None)
            end_date = filters.get("end_date", None)

            start_bill_folio = if_not_none_return_number(filters.get("start_bill_folio", None))
            end_bill_folio = if_not_none_return_number(filters.get("end_bill_folio", None))

            start_rep_folio = if_not_none_return_number(filters.get("start_complement_folio", None))
            end_rep_folio = if_not_none_return_number(filters.get("end_complement_folio", None))

            start_complement_if_folio = if_not_none_return_number(filters.get("start_complement_if_folio", None))
            end_complement_if_folio = if_not_none_return_number(filters.get("end_complement_if_folio", None))

            currencies = filters.get("currencies", None)

            bill_id = filters.get("bill_id", None)

            complement_id = filters.get("complement_id", None)

            status = filters.get("status", None)

            if start_date is not None:
                start_date = datetime.strptime(start_date, FormatStrings.PAYMENT_SUPPLEMENT_DATE_FILTER_SYNTAX.value).date()

            if end_date is not None:
                end_date = datetime.strptime(end_date, FormatStrings.PAYMENT_SUPPLEMENT_DATE_FILTER_SYNTAX.value).date()

            if companies is None and customers is None and start_date is None and end_date is None and start_bill_folio is None and end_bill_folio is None and start_rep_folio is None and end_rep_folio is None and currencies is None and bill_id is None and complement_id is None and start_complement_if_folio is None and end_complement_if_folio is None and status is None:
                return []

            formatted_folio_subquery = (
                select(
                    PaymentSupplementDoctoRel.payment_supplement_id,
                    func.array_agg(InvoiceFixData.formatted_folio.distinct()).label("related_invoice_formatted_folios"),
                    func.array_agg(Invoice.exchange_rate).label("exchange_rate_invoice")
                )
                .join(Invoice, PaymentSupplementDoctoRel.invoice_id == Invoice.invoice_id)
                .join(InvoiceFixData, Invoice.invoice_id == InvoiceFixData.invoice_id)
                .group_by(PaymentSupplementDoctoRel.payment_supplement_id)
                .subquery()
            )

            pay_id_subquery = (
                select(
                    PaymentSupplementComplement.payment_supplement_id,
                    func.array_agg(PaymentSupplementComplement.pay_id.distinct()).label("related_pay_ids")
                )
                .group_by(PaymentSupplementComplement.payment_supplement_id)
                .subquery()
            )

            ElectronicPostmarkInvoice = aliased(ElectronicPostmark)

            RelatedPaymentSupplement = aliased(PaymentSupplement)
            RelatedPaymentSupplementFixedData = aliased(PaymentSupplementFixedData)

            query = (
                select(
                    PaymentSupplement.payment_supplement_id.label("id"),
                    PaymentSupplement.payment_currency,
                    PaymentSupplement.folio,
                    PaymentSupplement.created_at,
                    PaymentSupplementFixedData.pago_fecha_pago,
                    PaymentSupplementFixedData.formatted_folio.label("folio_rep"),
                    Company.name.label("company"),
                    Company.company_id,
                    Customers.long_name.label("customer"),
                    Customers.short_name.label("customer_short_name"),
                    Customers.name.label("customer_name"),
                    Customers.customer_id,
                    Customers.rfc.label("customer_rfc"),
                    CatStatus.name.label("status"),
                    Subsidiaries.name.label("subsidiary_name"),
                    Subsidiaries.subsidiary_id,
                    ElectronicPostmark.electronic_postmark_id,
                    ElectronicPostmark.tracking_folio.label("complement_if_folio"),
                    ElectronicPostmark.uuid_postmark.label("complement_uuid_sat"),
                    ElectronicPostmark.document_name,
                    ElectronicPostmark.error.label("electronic_postmark_error"),
                    ElectronicPostmarkInvoice.uuid_postmark.label("bill_uuid_sat"),
                    InvoiceFixData.formatted_folio.label("bill_if_folio"),
                    RelatedPaymentSupplementFixedData.formatted_folio.label("related_payment_supplement_formated_folio"),
                    Payment.reference_bankfeed.label("sap_reference"),
                    BankDeposit.exchange_type.label("exchange_rate_bank_deposit"),
                    BankDeposit.bank_link,
                    formatted_folio_subquery.c.related_invoice_formatted_folios,
                    formatted_folio_subquery.c.exchange_rate_invoice,
                    pay_id_subquery.c.related_pay_ids
                ).join(
                    Subsidiaries, Subsidiaries.subsidiary_id == PaymentSupplement.subsidiary_id, isouter=True
                ).join(
                    PaymentSupplementFixedData, PaymentSupplementFixedData.payment_supplement_id == PaymentSupplement.payment_supplement_id, isouter=True
                ).join(
                    Company, PaymentSupplementFixedData.company_id == Company.company_id, isouter=True
                ).join(
                    Customers, PaymentSupplementFixedData.customer_id == Customers.customer_id, isouter=True
                ).join(
                    ObjectStatus, ObjectStatus.object_status_id == PaymentSupplement.object_status_id, isouter=True
                ).join(
                    CatStatus, CatStatus.cat_status_id == ObjectStatus.cat_status_id, isouter=True
                ).join(
                    PaymentSupplementDoctoRel, PaymentSupplementDoctoRel.payment_supplement_id == PaymentSupplement.payment_supplement_id, isouter=True
                ).join(
                    Invoice, PaymentSupplementDoctoRel.invoice_id == Invoice.invoice_id, isouter=True
                ).join(
                    InvoiceFixData, Invoice.invoice_id == InvoiceFixData.invoice_id, isouter=True
                ).join(
                    ElectronicPostmark, ElectronicPostmark.cfdi_id == PaymentSupplement.payment_supplement_id, isouter=True
                ).join(
                    ElectronicPostmarkInvoice, ElectronicPostmarkInvoice.cfdi_id == Invoice.invoice_id, isouter=True
                ).join(
                    CfdisRelationship, CfdisRelationship.related_document_id == PaymentSupplement.payment_supplement_id, isouter=True
                ).join(
                    RelatedPaymentSupplement, RelatedPaymentSupplement.payment_supplement_id == CfdisRelationship.document_id, isouter=True
                ).join(
                    RelatedPaymentSupplementFixedData, RelatedPaymentSupplementFixedData.payment_supplement_id == RelatedPaymentSupplement.payment_supplement_id, isouter=True
                ).join(
                    Payment, Payment.payment_id == PaymentSupplement.payment_id, isouter=True
                ).join(
                    BankDeposit, BankDeposit.bank_deposit_id == Payment.bank_deposit_id, isouter=True
                ).join(
                    formatted_folio_subquery, formatted_folio_subquery.c.payment_supplement_id == PaymentSupplement.payment_supplement_id, isouter=True
                ).join(
                    pay_id_subquery, pay_id_subquery.c.payment_supplement_id == PaymentSupplement.payment_supplement_id, isouter=True
                ).join(
                    PaymentSupplementGroup, PaymentSupplementGroup.payment_supplement_id == PaymentSupplement.payment_supplement_id, isouter=status == "creadoComplements"
                ).filter(
                    PaymentSupplement.object_status_id != PaymentSupplementStatus.AGRUPADO.value
                ).distinct(
                    PaymentSupplement.payment_supplement_id
                ).order_by(
                    PaymentSupplement.payment_supplement_id,
                    PaymentSupplement.created_at.asc()
                )
            )
            if status != "creadoComplements":
                query = query.filter(PaymentSupplement.object_status_id != PaymentSupplementStatus.CREADO.value)

            query = apply_filter(query, companies, PaymentSupplementFixedData.company_id, "in")
            query = apply_filter(query, customers, PaymentSupplementFixedData.customer_id, "in")
            query = apply_filter(query, start_date if start_date and end_date else None, PaymentSupplementFixedData.pago_fecha_pago, "between", end_date)
            query = apply_filter(query, start_bill_folio if start_bill_folio and end_bill_folio else None, PaymentSupplement.folio, "between", end_bill_folio)
            query = apply_filter(query, start_complement_if_folio if start_complement_if_folio and end_complement_if_folio else None, ElectronicPostmark.tracking_folio, "between", end_complement_if_folio)
            query = apply_filter(query, currencies, PaymentSupplement.payment_currency, "in")
            query = apply_filter(query, bill_id, ElectronicPostmarkInvoice.uuid_postmark, "equal")
            query = apply_filter(query, complement_id, ElectronicPostmark.uuid_postmark, "equal")
            if start_date and not end_date:
                query = apply_filter(query, start_date, PaymentSupplementFixedData.pago_fecha_pago, "greater")

            filteredPaymentSupplements = self.session_manager.session.exec(query).all()
            
            count_query = (
                select(
                    CatStatus.name.label("status_name"),
                    func.count(PaymentSupplement.payment_supplement_id.distinct()).label("status_count")
                )
                .join(Subsidiaries, Subsidiaries.subsidiary_id == PaymentSupplement.subsidiary_id, isouter=True)
                .join(PaymentSupplementFixedData, PaymentSupplementFixedData.payment_supplement_id == PaymentSupplement.payment_supplement_id, isouter=True)
                .join(Company, PaymentSupplementFixedData.company_id == Company.company_id, isouter=True)
                .join(Customers, PaymentSupplementFixedData.customer_id == Customers.customer_id, isouter=True)
                .join(ObjectStatus, ObjectStatus.object_status_id == PaymentSupplement.object_status_id, isouter=True)
                .join(CatStatus, CatStatus.cat_status_id == ObjectStatus.cat_status_id, isouter=True)
                .join(PaymentSupplementDoctoRel, PaymentSupplementDoctoRel.payment_supplement_id == PaymentSupplement.payment_supplement_id, isouter=True)
                .join(Invoice, PaymentSupplementDoctoRel.invoice_id == Invoice.invoice_id, isouter=True)
                .join(InvoiceFixData, Invoice.invoice_id == InvoiceFixData.invoice_id, isouter=True)
                .join(ElectronicPostmark, ElectronicPostmark.cfdi_id == PaymentSupplement.payment_supplement_id, isouter=True)
                .join(ElectronicPostmarkInvoice, ElectronicPostmarkInvoice.cfdi_id == Invoice.invoice_id, isouter=True)
                .join(CfdisRelationship, CfdisRelationship.related_document_id == PaymentSupplement.payment_supplement_id, isouter=True)
                .join(RelatedPaymentSupplement, RelatedPaymentSupplement.payment_supplement_id == CfdisRelationship.document_id, isouter=True)
                .join(RelatedPaymentSupplementFixedData, RelatedPaymentSupplementFixedData.payment_supplement_id == RelatedPaymentSupplement.payment_supplement_id, isouter=True)
                .join(Payment, Payment.payment_id == PaymentSupplement.payment_id, isouter=True)
                .filter(PaymentSupplement.object_status_id != PaymentSupplementStatus.AGRUPADO.value)
                .group_by(CatStatus.name)
            )

            count_query = apply_filter(count_query, companies, PaymentSupplementFixedData.company_id, "in")
            count_query = apply_filter(count_query, customers, PaymentSupplementFixedData.customer_id, "in")
            count_query = apply_filter(count_query, start_date if start_date and end_date else None, PaymentSupplementFixedData.pago_fecha_pago, "between", end_date)
            count_query = apply_filter(count_query, start_bill_folio if start_bill_folio and end_bill_folio else None, PaymentSupplement.folio, "between", end_bill_folio)
            count_query = apply_filter(count_query, start_complement_if_folio if start_complement_if_folio and end_complement_if_folio else None, ElectronicPostmark.tracking_folio, "between", end_complement_if_folio)
            count_query = apply_filter(count_query, currencies, PaymentSupplement.payment_currency, "in")
            count_query = apply_filter(count_query, bill_id, ElectronicPostmarkInvoice.uuid_postmark, "equal")
            count_query = apply_filter(count_query, complement_id, ElectronicPostmark.uuid_postmark, "equal")
            if start_date and not end_date:
                count_query = apply_filter(count_query, start_date, PaymentSupplementFixedData.pago_fecha_pago, "greater")

            count_results = self.session_manager.session.exec(count_query).all()
            counts = {
                "total": 0,
                "pendiente": 0,
                "creado": 0,
                "timbrado": 0,
                "cancelado": 0,
                "error": 0,
                "env cancelacion": 0,
                "agrupado": 0,
                "por sustituir": 0,
            }

            for status_name, count in count_results:
                status_lower = status_name.lower()
                if status_lower in counts:
                    counts[status_lower] = count
                if status_lower != "creado":
                    counts["total"] += count

            final_output = {
                "counts": counts,
                "filteredSupplements": filteredPaymentSupplements
            }

            return final_output
        except Exception as e:
            self.logger.error(f"\nError at get_payments_complement: {str(e)}\n")
            return {"error": str(e)}

    def get_pue_invoices(self, filters):
        try:
            PUE_cat_metodopago_sat_id = self.session_manager.session.query(CatMetodoPagoSat.cat_metodopago_sat_id).where(CatMetodoPagoSat.short_name == "PUE").first()
            if PUE_cat_metodopago_sat_id is None:
                raise Exception("PUE cat_metodopago_sat_id not found")
            PUE_cat_metodopago_sat_id = PUE_cat_metodopago_sat_id[0]

            PENDIENTE_DE_PAGO_object_status_id = Facturas.PENDIENTE_DE_PAGO.value
            PARCIALMENTE_PAGADA_object_status_id = Facturas.PAGADA_PARCIALMENTE.value
            PAGADA_object_status_id = Facturas.PAGADA.value

            status = [
                PENDIENTE_DE_PAGO_object_status_id,
                PARCIALMENTE_PAGADA_object_status_id,
                PAGADA_object_status_id
            ]

            company = filters.get("company", None)

            customer = filters.get("customer", None)

            start_date = filters.get("start_date", None)

            end_date = filters.get("end_date", None)

            if start_date is not None:
                start_date = datetime.strptime(start_date, FormatStrings.PAYMENT_SUPPLEMENT_DATE_FILTER_SYNTAX.value).date()

            if end_date is not None:
                end_date = datetime.strptime(end_date, FormatStrings.PAYMENT_SUPPLEMENT_DATE_FILTER_SYNTAX.value).date()

            query = (
                select(
                    Invoice.date_invoice,
                    Invoice.invoice_id.label("id"),
                    InvoiceFixData.formatted_folio.label("folio"),
                    CatMetodoPagoSat.short_name.label("metodo_pago"),
                    Customers.long_name.label("customer"),
                    Customers.short_name.label("customer_id"),
                    Customers.rfc,
                    Company.name.label("company"),
                    CatStatus.name.label("status"),
                ).join(
                    CatMetodoPagoSat, Invoice.cat_metodopago_sat_id == CatMetodoPagoSat.cat_metodopago_sat_id, isouter=True
                ).join(
                    Customers, Invoice.customer_id == Customers.customer_id, isouter=True
                ).join(
                    Company, Invoice.company_id == Company.company_id, isouter=True
                ).join(
                    InvoiceFixData, Invoice.invoice_id == InvoiceFixData.invoice_id, isouter=True
                ).join(
                    ObjectStatus, ObjectStatus.object_status_id == Invoice.object_status_id, isouter=True
                ).join(
                    CatStatus, CatStatus.cat_status_id == ObjectStatus.cat_status_id, isouter=True
                ).order_by(Customers.long_name.asc())
            ).where(
                Invoice.cat_metodopago_sat_id == PUE_cat_metodopago_sat_id
            ).where(
                Invoice.object_status_id.in_(status)
            )

            if company is not None:
                query = query.where(Invoice.company_id == company)

            if customer is not None:
                query = query.where(Invoice.customer_id == customer)

            if start_date is not None and end_date is not None:
                query = query.where(Invoice.date_invoice.between(start_date, end_date))
            
            if start_date is not None and end_date is None:
                query = query.where(Invoice.date_invoice >= start_date)

            if end_date is not None and start_date is None and company is None and customer is None:
                query = query.limit(100)

            allPUEInvoices = self.session_manager.session.exec(query).all()
            return allPUEInvoices
        except Exception as e:
            self.logger.error(f"\nError at get_pue_invoices: {str(e)}\n")
            return {"error": str(e)}

    def update_invoices_ppd(self, invoice_ids, context):
        try:
            PPD_cat_metodopago_sat_id = CatMetodoPagoSatIds.PPD.value

            for invoice_id in invoice_ids:
                foundInvoice = self.session_manager.session.query(Invoice).filter(Invoice.invoice_id == invoice_id).one_or_none()
                ensure_instance_or_exception(foundInvoice, f"Invoice with id {invoice_id} not found")
                foundInvoice.cat_metodopago_sat_id = PPD_cat_metodopago_sat_id
                foundInvoice.updated_at = pendulum.now(TZ)
                foundInvoice.updated_by = context.get("email")

                self.session_manager.session.add(foundInvoice)
                self.session_manager.session.commit()

                foundPaymentInvoices = self.session_manager.session.query(
                    PaymentInvoice
                ).filter(PaymentInvoice.invoice_id == invoice_id).all()

                if not foundPaymentInvoices:
                    foundCreditNoteInvoice = self.session_manager.session.query(
                        CreditNoteInvoice
                    ).filter(
                        CreditNoteInvoice.invoice_id == invoice_id,
                    ).all()

                    if foundCreditNoteInvoice:
                        logger.warning(f"REP: Payment Supplement will not be created, because the Invoice with id {invoice_id} has {len(foundCreditNoteInvoice)} Credit Note Invoice instance(s) associated")
                    else:
                        logger.warning(f"REP: Couldn't find any Credit Note Invoice or Payment Invoice instance for the Invoice with id {invoice_id}, the Payment Supplement wont be created but Invoice will be updated to PPD")
                    return random.randint(1, 1000)
                
                created_payment_supplements = []
                
                for paymentInvoice in foundPaymentInvoices:
                    result = self.create_payment_supplement_internal(
                        payments=[
                            {
                                "payment_id": paymentInvoice.payment_id,
                                "invoices_ids": [
                                    {
                                        "invoice_id": paymentInvoice.invoice_id,
                                    }
                                ]
                            }
                        ],
                        customer_id=paymentInvoice.customer_id,
                        subsidiary_id=paymentInvoice.subsidiary_id,
                        company_id=paymentInvoice.company_id,
                        context=context,
                        dont_create_supplement_group=True
                    )
                    if result.get("error") is not None:
                        self.logger.error(f"REP: Could not create payment supplement for Payment with id {paymentInvoice.payment_id} and Invoice with id {paymentInvoice.invoice_id} and PaymentInvoice with id {paymentInvoice.payment_invoice_id} - {result['error']}")
                    else:
                        self.logger.info(f"REP: Successfully created payment supplement for Payment with id {paymentInvoice.payment_id} and Invoice with id {paymentInvoice.invoice_id} and PaymentInvoice with id {paymentInvoice.payment_invoice_id}")
                        created_payment_supplements.append(result)
                return created_payment_supplements

        except Exception as e:
            self.logger.error(f"\nError at update_invoices_ppd: {str(e)}\n")
            return {"error": str(e)}

    def internal_cancelation_payment_complement(self, id):
        try:
            CANCELADO_object_status_id = PaymentSupplementStatus.CANCELADO.value
            CREADO_object_status_id = PaymentSupplementStatus.CREADO.value

            foundPayment = self.session_manager.session.query(
                PaymentSupplement,
                PaymentSupplementFixedData,
                PaymentSupplementTotalTaxes,
                PaymentSupplementDataBanking,
            ).join(
                PaymentSupplementFixedData, PaymentSupplementFixedData.payment_supplement_id == PaymentSupplement.payment_supplement_id, isouter = True
            ).join(
                PaymentSupplementDataBanking, PaymentSupplementDataBanking.payment_supplement_data_banking_id == PaymentSupplement.payment_supplement_data_banking_id, isouter = True
            ).join(
                PaymentSupplementTotalTaxes, PaymentSupplementTotalTaxes.payment_supplement_id == PaymentSupplement.payment_supplement_id, isouter = True
            ).filter(PaymentSupplement.payment_supplement_id == id).one_or_none()

            if foundPayment is None:
                return {"error": f"Payment Supplement with id {id} not found"}

            [
                foundPaymentSupplement, 
                foundPaymentSupplementFixedData,
                foundPaymentSupplementTotalTaxes,
                foundPaymentSupplementDataBanking,
            ] = foundPayment

            if foundPaymentSupplement is None:
                return {"error": f"Payment Supplement with id {id} not found"}
            if foundPaymentSupplementFixedData is None:
                return {"error": f"Payment Supplement Fixed Data not found"}
            if foundPaymentSupplementTotalTaxes is None:
                return {"error": f"Payment Supplement Total Taxes not found"}

            if not foundPaymentSupplement.payment_amount or foundPaymentSupplement.payment_amount is None:
                return {"error": f"Payment Supplement with id {id} has no payment amount"}

            foundPaymentSupplement.object_status_id = CANCELADO_object_status_id
            foundPaymentSupplement.updated_at = pendulum.now(TZ)

            duplicatedPaymentSupplement = PaymentSupplement(
                payment_supplement_id=uuid7(),
                payment_supplement_data_banking_id=foundPaymentSupplement.payment_supplement_data_banking_id or None,
                folio=foundPaymentSupplement.folio or None,
                subsidiary_id=foundPaymentSupplement.subsidiary_id or None,
                payment_id=foundPaymentSupplement.payment_id or None,
                object_status_id=CREADO_object_status_id,
                payment_supplement_year=foundPaymentSupplement.payment_supplement_year or None,
                payment_operation_number=foundPaymentSupplement.payment_operation_number or None,
                payment_amount=foundPaymentSupplement.payment_amount or None,
                payment_exchange_rate=foundPaymentSupplement.payment_exchange_rate or None,
                payment_currency=foundPaymentSupplement.payment_currency or None,
                cat_moneda_sat_id=foundPaymentSupplement.cat_moneda_sat_id or None,
                payment_forma_pago=foundPaymentSupplement.payment_forma_pago or None,
                cat_formapago_sat_id=foundPaymentSupplement.cat_formapago_sat_id or None,
                created_by=foundPaymentSupplement.created_by or None,
                created_at=pendulum.now(TZ)
            )

            duplicatedPaymentSupplementFixedData = PaymentSupplementFixedData(
                payment_supplement_fixed_data_id=uuid7(),
                payment_supplement_id=duplicatedPaymentSupplement.payment_supplement_id,
                formatted_folio=foundPaymentSupplementFixedData.formatted_folio or None,
                company_id=foundPaymentSupplementFixedData.company_id or None,
                company_zip_code=foundPaymentSupplementFixedData.company_zip_code or None,
                regimen_fiscal_emisor=foundPaymentSupplementFixedData.regimen_fiscal_emisor or None,
                rfc_emisor_cuenta_ordenante=foundPaymentSupplementFixedData.rfc_emisor_cuenta_ordenante or None,
                pago_fecha_pago=foundPaymentSupplementFixedData.pago_fecha_pago or None,
                rfc_receptor=foundPaymentSupplementFixedData.rfc_receptor or None,
                customer_id=foundPaymentSupplementFixedData.customer_id or None,
                customer_name_id=foundPaymentSupplementFixedData.customer_name_id or None,
                customer_address_id=foundPaymentSupplementFixedData.customer_address_id or None,
                ri=foundPaymentSupplementFixedData.ri or None,
                id_direccion_emision=foundPaymentSupplementFixedData.id_direccion_emision or None,
                id_externo_receptor=foundPaymentSupplementFixedData.id_externo_receptor or None,
                receptor_short_name=foundPaymentSupplementFixedData.receptor_short_name or None,
                receptor_name=foundPaymentSupplementFixedData.receptor_name or None,
                regimen_fiscal_receptor=foundPaymentSupplementFixedData.regimen_fiscal_receptor or None,
                domicilio_fiscal_receptor=foundPaymentSupplementFixedData.domicilio_fiscal_receptor or None,
                created_by=foundPaymentSupplementFixedData.created_by or None,
                created_at=pendulum.now(TZ)
            )

            duplicatedPaymentSupplementTotalTaxes = PaymentSupplementTotalTaxes(
                payment_supplement_total_taxes_id=uuid7(),
                payment_supplement_id=duplicatedPaymentSupplement.payment_supplement_id,
                total_base_iva_exento=foundPaymentSupplementTotalTaxes.total_base_iva_exento,
                total_impuesto_iva_cero=foundPaymentSupplementTotalTaxes.total_impuesto_iva_cero,
                total_base_iva_cero=foundPaymentSupplementTotalTaxes.total_base_iva_cero,
                total_impuesto_iva_8=foundPaymentSupplementTotalTaxes.total_impuesto_iva_8,
                total_base_iva_8=foundPaymentSupplementTotalTaxes.total_base_iva_8,
                total_impuesto_iva_16=foundPaymentSupplementTotalTaxes.total_impuesto_iva_16,
                total_base_iva_16=foundPaymentSupplementTotalTaxes.total_base_iva_16,
                total_retenciones_ieps=foundPaymentSupplementTotalTaxes.total_retenciones_ieps,
                total_retenciones_isr=foundPaymentSupplementTotalTaxes.total_retenciones_isr,
                total_retenciones_iva=foundPaymentSupplementTotalTaxes.total_retenciones_iva,
                created_by=foundPaymentSupplementTotalTaxes.created_by or None,
                created_at=pendulum.now(TZ)
            )

            duplicatedPaymentSupplementDataBanking = None

            if foundPaymentSupplementDataBanking is not None:
                duplicatedPaymentSupplementDataBanking = PaymentSupplementDataBanking(
                    payment_supplement_data_banking_id=uuid7(),
                    cat_banking_institution_id=foundPaymentSupplementDataBanking.cat_banking_institution_id or None,
                    pago_rfc_emisor_cta_ord=foundPaymentSupplementDataBanking.pago_rfc_emisor_cta_ord or None,
                    pago_nom_banco_ord_ext=foundPaymentSupplementDataBanking.pago_nom_banco_ord_ext or None,
                    pago_cta_ordenante=foundPaymentSupplementDataBanking.pago_cta_ordenante or None,
                    pago_rfc_emisor_cta_ben=foundPaymentSupplementDataBanking.pago_rfc_emisor_cta_ben or None,
                    pago_cta_beneficiario=foundPaymentSupplementDataBanking.pago_cta_beneficiario or None,
                    pago_tipo_cad_pago=foundPaymentSupplementDataBanking.pago_tipo_cad_pago or None,
                    pago_cert_pago=foundPaymentSupplementDataBanking.pago_cert_pago or None,
                    pago_cad_pago=foundPaymentSupplementDataBanking.pago_cad_pago or None,
                    pago_sello_pago=foundPaymentSupplementDataBanking.pago_sello_pago or None,
                    created_by=foundPaymentSupplementDataBanking.created_by or None,
                    created_at=pendulum.now(TZ)
                )

            self.session_manager.session.add(duplicatedPaymentSupplement)
            self.session_manager.session.add(duplicatedPaymentSupplementFixedData)
            self.session_manager.session.add(duplicatedPaymentSupplementTotalTaxes)
            self.session_manager.session.commit()

            if duplicatedPaymentSupplementDataBanking is not None:
                self.session_manager.session.add(duplicatedPaymentSupplementDataBanking)

            self.session_manager.session.add(foundPaymentSupplement)

            allAsociatedComplements = self.session_manager.session.query(
                PaymentSupplementComplement.payment_supplement_complement_id,
                PaymentSupplementComplement.payment_supplement_id,
                PaymentSupplementComplement.payment_supplement_data_banking_id,
                PaymentSupplementComplement.payment_supplement_tax_id,
                PaymentSupplementComplement.payment_id,
                PaymentSupplementComplement.payment_forma_pago,
                PaymentSupplementComplement.cat_formapago_sat_id,
                PaymentSupplementComplement.pago_fecha_pago,
                PaymentSupplementComplement.payment_currency,
                PaymentSupplementComplement.payment_exchange_rate,
                PaymentSupplementComplement.payment_pago_monto,
                PaymentSupplementComplement.payment_operation_number,
                PaymentSupplementComplement.payment_objeto_imp_dr,
                PaymentSupplementComplement.pay_id,
                PaymentSupplementComplement.created_by
            ).filter(
                PaymentSupplementComplement.payment_supplement_id == foundPaymentSupplement.payment_supplement_id
            ).all()

            if not allAsociatedComplements:
                return {"error": f"Payment Supplement Complements not found"}

            for paymentSupplementComplement in allAsociatedComplements:

                foundComplementTaxes = self.session_manager.session.query(
                    PaymentSupplementTaxes.payment_supplement_tax_id,
                    PaymentSupplementTaxes.payment_supplement_id,
                    PaymentSupplementTaxes.cat_tax_id,
                    PaymentSupplementTaxes.base,
                    PaymentSupplementTaxes.importe,
                    PaymentSupplementTaxes.codigo_multiple,
                    PaymentSupplementTaxes.created_by
                ).filter(
                    paymentSupplementComplement.payment_supplement_tax_id == PaymentSupplementTaxes.payment_supplement_tax_id
                ).one_or_none()

                seq_repo = SequenceRepository()

                if foundComplementTaxes is None:
                    return {"error": f"Payment Supplement Taxes not found in Payment Supplement Complement with id {paymentSupplementComplement.payment_supplement_complement_id}"}
                
                duplicatedComplementTaxes = PaymentSupplementTaxes(
                    payment_supplement_tax_id=uuid7(),
                    payment_supplement_id=duplicatedPaymentSupplement.payment_supplement_id,
                    cat_tax_id=foundComplementTaxes.cat_taxes_id or None,
                    base=foundComplementTaxes.base or None,
                    importe=foundComplementTaxes.importe or None,
                    codigo_multiple=foundComplementTaxes.codigo_multiple or None,
                    created_by=foundComplementTaxes.created_by or None,
                    created_at=pendulum.now(TZ)
                )

                duplicatedPaymentSupplementComplement = PaymentSupplementComplement(
                    payment_supplement_complement_id=uuid7(),
                    payment_supplement_id=duplicatedPaymentSupplement.payment_supplement_id,
                    payment_supplement_data_banking_id=getattr(duplicatedPaymentSupplementDataBanking, 'payment_supplement_data_banking_id', None),
                    payment_supplement_tax_id=duplicatedComplementTaxes.payment_supplement_tax_id or None,
                    payment_id=paymentSupplementComplement.payment_id or None,
                    payment_forma_pago=paymentSupplementComplement.payment_forma_pago or None,
                    cat_formapago_sat_id=paymentSupplementComplement.cat_formapago_sat_id or None,
                    pago_fecha_pago=paymentSupplementComplement.pago_fecha_pago or None,
                    payment_currency=paymentSupplementComplement.payment_currency or None,
                    payment_exchange_rate=paymentSupplementComplement.payment_exchange_rate or None,
                    payment_pago_monto=paymentSupplementComplement.payment_pago_monto or None,
                    payment_operation_number=paymentSupplementComplement.payment_operation_number or None,
                    payment_objeto_imp_dr=paymentSupplementComplement.payment_objeto_imp_dr or None,
                    pay_id=seq_repo.get_nextval(PAYMENT_SUPPLEMENT_COMPLEMENT_COUNTER),
                    created_by=paymentSupplementComplement.created_by or None,
                    created_at=pendulum.now(TZ)
                )

                self.session_manager.session.add(duplicatedComplementTaxes)
                self.session_manager.session.commit()
                self.session_manager.session.add(duplicatedPaymentSupplementComplement)

                allAsociatedDoctoRel = self.session_manager.session.query(
                    PaymentSupplementDoctoRel.payment_supplement_docto_rel_id,
                    PaymentSupplementDoctoRel.payment_supplement_id,
                    PaymentSupplementDoctoRel.payment_supplement_complement_id,
                    PaymentSupplementDoctoRel.payment_supplement_tax_id,
                    PaymentSupplementDoctoRel.invoice_id,
                    PaymentSupplementDoctoRel.folio,
                    PaymentSupplementDoctoRel.serie,
                    PaymentSupplementDoctoRel.objeto_impuesto,
                    PaymentSupplementDoctoRel.equivalencia,
                    PaymentSupplementDoctoRel.importe_saldo_insoluto,
                    PaymentSupplementDoctoRel.importe_pagado,
                    PaymentSupplementDoctoRel.importe_saldo_anterior,
                    PaymentSupplementDoctoRel.parcialidad,
                    PaymentSupplementDoctoRel.metodo_pago,
                    PaymentSupplementDoctoRel.cat_metodopago_sat_id,
                    PaymentSupplementDoctoRel.moneda,
                    PaymentSupplementDoctoRel.cat_moneda_sat_id,
                    PaymentSupplementDoctoRel.uuid_docto_rel,
                    PaymentSupplementDoctoRel.created_by
                ).filter(
                    PaymentSupplementDoctoRel.payment_supplement_complement_id == paymentSupplementComplement.payment_supplement_complement_id
                ).all()

                if not allAsociatedDoctoRel:
                    return {"error": f"Payment Supplement DoctoRel not found in Payment Supplement Complement with id {paymentSupplementComplement.payment_supplement_complement_id}"}

                for paymentSupplementDoctoRel in allAsociatedDoctoRel:
                    foundDoctoRelTaxes = self.session_manager.session.query(
                        PaymentSupplementTaxes.payment_supplement_tax_id,
                        PaymentSupplementTaxes.payment_supplement_id,
                        PaymentSupplementTaxes.cat_tax_id,
                        PaymentSupplementTaxes.base,
                        PaymentSupplementTaxes.importe,
                        PaymentSupplementTaxes.codigo_multiple,
                        PaymentSupplementTaxes.created_by
                    ).filter(
                        paymentSupplementDoctoRel.payment_supplement_tax_id == PaymentSupplementTaxes.payment_supplement_tax_id
                    ).one_or_none()

                    if foundDoctoRelTaxes is None:
                        return {"error": f"Payment Supplement Taxes not found in Payment Supplement DoctoRel with id {paymentSupplementDoctoRel.payment_supplement_docto_rel_id}"}

                    duplicatedDoctoRelTaxes = PaymentSupplementTaxes(
                        payment_supplement_tax_id=uuid7(),
                        payment_supplement_id=duplicatedPaymentSupplement.payment_supplement_id,
                        cat_tax_id=foundDoctoRelTaxes.cat_taxes_id or None,
                        base=foundDoctoRelTaxes.base or None,
                        importe=foundDoctoRelTaxes.importe or None,
                        codigo_multiple=foundDoctoRelTaxes.codigo_multiple or None,
                        created_by=foundDoctoRelTaxes.created_by or None,
                        created_at=pendulum.now(TZ)
                    )

                    duplicatedPaymentSupplementDoctoRel = PaymentSupplementDoctoRel(
                        payment_supplement_docto_rel_id=uuid7(),
                        payment_supplement_id=duplicatedPaymentSupplement.payment_supplement_id,
                        payment_supplement_complement_id=duplicatedPaymentSupplementComplement.payment_supplement_complement_id,
                        payment_supplement_tax_id=duplicatedDoctoRelTaxes.payment_supplement_tax_id or None,
                        invoice_id=paymentSupplementDoctoRel.invoice_id or None,
                        folio=paymentSupplementDoctoRel.folio or None,
                        serie=paymentSupplementDoctoRel.serie or None,
                        objeto_impuesto=paymentSupplementDoctoRel.objeto_impuesto or None,
                        equivalencia=paymentSupplementDoctoRel.equivalencia or None,
                        importe_saldo_insoluto=paymentSupplementDoctoRel.importe_saldo_insoluto or None,
                        importe_pagado=paymentSupplementDoctoRel.importe_pagado or None,
                        importe_saldo_anterior=paymentSupplementDoctoRel.importe_saldo_anterior or None,
                        parcialidad=paymentSupplementDoctoRel.parcialidad or None,
                        metodo_pago=paymentSupplementDoctoRel.metodo_pago or None,
                        cat_metodopago_sat_id=paymentSupplementDoctoRel.cat_metodopago_sat_id or None,
                        moneda=paymentSupplementDoctoRel.moneda or None,
                        cat_moneda_sat_id=paymentSupplementDoctoRel.cat_moneda_sat_id or None,
                        uuid_docto_rel=paymentSupplementDoctoRel.uuid_docto_rel or None,
                        created_by=paymentSupplementDoctoRel.created_by or None,
                        created_at=pendulum.now(TZ)
                    )

                    self.session_manager.session.add(duplicatedDoctoRelTaxes)
                    self.session_manager.session.commit()
                    self.session_manager.session.add(duplicatedPaymentSupplementDoctoRel)

            return random.randint(1, 1000)
        except Exception as e:
            self.logger.error(f"\nError at internal_cancelation_payment_complement: {str(e)}\n")
            return {"error": str(e)} 

    def get_related_invoices_payment_complement(self, id):
        try:
            result = []

            allAsociatedComplements = self.session_manager.session.query(
                PaymentSupplementComplement.payment_supplement_complement_id.label("id"),
                PaymentSupplementComplement.payment_supplement_complement_id,
                PaymentSupplementComplement.payment_id,
                Payment.bank_deposit_id,
                BankDeposit.reference_bankfeed,
                BankDeposit.customer_id,
                BankDeposit.bank_deposit_date,
                BankDeposit.exchange_type,
                BankDeposit.cat_moneda_sat_id,
                Customers.name.label("customer_name"),
                CatMonedaSat.name.label("currency_name"),
                CatMonedaSat.short_name.label("currency_short_name"),
            ).join(
                Payment, Payment.payment_id == PaymentSupplementComplement.payment_id, isouter=True
            ).join(
                BankDeposit, BankDeposit.bank_deposit_id == Payment.bank_deposit_id, isouter=True
            ).join(
                Customers, Customers.customer_id == BankDeposit.customer_id, isouter=True
            ).join(
                CatMonedaSat, CatMonedaSat.cat_moneda_sat_id == BankDeposit.cat_moneda_sat_id, isouter=True
            ).filter(
                PaymentSupplementComplement.payment_supplement_id == id
            ).all()
            if not allAsociatedComplements:
                return {"error": f"Payment Supplement Complements not found"}

            for paymentSupplementComplement in allAsociatedComplements:
                complementDictionary = paymentSupplementComplement._asdict()

                foundDoctoRel = self.session_manager.session.query(
                    PaymentSupplementDoctoRel.payment_supplement_docto_rel_id.label("id"),
                    PaymentSupplementDoctoRel.invoice_id,
                    PaymentSupplementDoctoRel.parcialidad,
                    PaymentSupplementDoctoRel.importe_saldo_insoluto,
                    PaymentSupplementDoctoRel.importe_saldo_anterior,
                    PaymentSupplementDoctoRel.importe_pagado,
                    Invoice.subtotal,
                    Invoice.total,
                    Invoice.date_invoice,
                    Invoice.exchange_rate,
                    Invoice.cat_moneda_sat_id,
                    Customers.name.label("customer_name"),
                    Customers.short_name.label("customer_short_name"),
                    Invoice.iva_amount,
                    InvoiceFixData.formatted_folio.label("invoice_folio"),
                    CatStatus.name.label("status"),
                    CatMonedaSat.short_name.label("currency"),
                    Subsidiaries.name.label("subsidiary_name"),
                    ElectronicPostmark.uuid_postmark.label("invoice_uuid_sat"),
                ).join(
                    Invoice, Invoice.invoice_id == PaymentSupplementDoctoRel.invoice_id, isouter=True
                ).join(
                    ObjectStatus, ObjectStatus.object_status_id == Invoice.object_status_id, isouter=True
                ).join(
                    CatStatus, CatStatus.cat_status_id == ObjectStatus.cat_status_id, isouter=True
                ).join(
                    CatMonedaSat, CatMonedaSat.cat_moneda_sat_id == Invoice.cat_moneda_sat_id, isouter=True
                ).join(
                    Subsidiaries, Subsidiaries.subsidiary_id == Invoice.subsidiary_id, isouter=True
                ).join(
                    InvoiceFixData, InvoiceFixData.invoice_id == PaymentSupplementDoctoRel.invoice_id, isouter=True
                ).join(
                    Customers, Customers.customer_id == Invoice.customer_id, isouter=True
                ).join(
                    ElectronicPostmark, ElectronicPostmark.cfdi_id == Invoice.invoice_id, isouter=True
                ).filter(
                    PaymentSupplementDoctoRel.payment_supplement_complement_id == paymentSupplementComplement.payment_supplement_complement_id
                ).distinct(
                    Invoice.invoice_id
                ).all()

                complementDictionary["invoices"] = []

                if not foundDoctoRel:
                    return {"error": f"Payment Supplement DoctoRel not found in Payment Supplement Complement with id {paymentSupplementComplement.payment_supplement_complement_id}"}

                for doctoRel in foundDoctoRel:
                    doctoRelDictionary = doctoRel._asdict()
                    complementDictionary["invoices"].append(doctoRelDictionary)

                result.append(complementDictionary)

            return result
        except Exception as e:
            self.logger.error(f"\nError at get_related_invoices_payment_complement: {str(e)}\n")
            return {"error": str(e)}

    def get_supplements_for_cancelation_with_substitution(self, selectedSupplement, dates):
        try:
            supplementCompanyIds = selectedSupplement.get("company_id", [])
            supplementCustomerId = selectedSupplement.get("customer_id", None)
            supplementSubsidiaryIds = selectedSupplement.get("subsidiary_id", [])

            if not supplementCompanyIds or not supplementCustomerId or not supplementSubsidiaryIds:
                raise PaymentSupplementError("Company, Customer or Subsidiary not found in selected supplement")

            start_date = dates.get("start_date", None)
            end_date = dates.get("end_date", None)

            if start_date is not None:
                start_date = datetime.strptime(start_date, FormatStrings.PAYMENT_SUPPLEMENT_DATE_FILTER_SYNTAX.value).date()

            if end_date is not None:
                end_date = datetime.strptime(end_date, FormatStrings.PAYMENT_SUPPLEMENT_DATE_FILTER_SYNTAX.value).date()

            ElectronicPostmarkInvoice = aliased(ElectronicPostmark)

            query = (
                select(
                    PaymentSupplement.payment_supplement_id.label("id"),
                    PaymentSupplement.payment_currency,
                    PaymentSupplement.folio,
                    PaymentSupplement.created_at,
                    PaymentSupplementFixedData.pago_fecha_pago,
                    PaymentSupplementFixedData.formatted_folio.label("folio_rep"),
                    PaymentSupplementFixedData.customer_id,
                    PaymentSupplementFixedData.company_id,
                    Company.name.label("company"),
                    Customers.long_name.label("customer"),
                    Customers.short_name.label("customer_short_name"),
                    CatStatus.name.label("status"),
                    Subsidiaries.name.label("subsidiary_name"),
                    ElectronicPostmark.electronic_postmark_id,
                    ElectronicPostmark.tracking_folio.label("complement_if_folio"),
                    ElectronicPostmark.uuid_postmark.label("complement_uuid_sat"),
                    ElectronicPostmarkInvoice.uuid_postmark.label("bill_uuid_sat"),
                    InvoiceFixData.formatted_folio.label("bill_if_folio"),
                    Payment.reference_bankfeed.label("sap_reference"),
                ).join(
                    Subsidiaries, Subsidiaries.subsidiary_id == PaymentSupplement.subsidiary_id, isouter=True
                ).join(
                    PaymentSupplementFixedData, PaymentSupplementFixedData.payment_supplement_id == PaymentSupplement.payment_supplement_id, isouter=True
                ).join(
                    Company, PaymentSupplementFixedData.company_id == Company.company_id, isouter=True
                ).join(
                    Customers, PaymentSupplementFixedData.customer_id == Customers.customer_id, isouter=True
                ).join(
                    ObjectStatus, ObjectStatus.object_status_id == PaymentSupplement.object_status_id, isouter=True
                ).join(
                    CatStatus, CatStatus.cat_status_id == ObjectStatus.cat_status_id, isouter=True
                ).join(
                    PaymentSupplementDoctoRel, PaymentSupplementDoctoRel.payment_supplement_id == PaymentSupplement.payment_supplement_id, isouter=True
                ).join(
                    Invoice, PaymentSupplementDoctoRel.invoice_id == Invoice.invoice_id, isouter=True
                ).join(
                    InvoiceFixData, Invoice.invoice_id == InvoiceFixData.invoice_id, isouter=True
                ).join(
                    ElectronicPostmark, ElectronicPostmark.cfdi_id == PaymentSupplement.payment_supplement_id, isouter=True
                ).join(
                    ElectronicPostmarkInvoice, ElectronicPostmarkInvoice.cfdi_id == Invoice.invoice_id, isouter=True
                ).join(
                    Payment, Payment.payment_id == PaymentSupplement.payment_id, isouter=True
                ).distinct(
                    PaymentSupplement.payment_supplement_id
                ).order_by(
                    PaymentSupplement.payment_supplement_id,
                    PaymentSupplement.created_at.asc()
                )
            ).filter(
                PaymentSupplementFixedData.company_id.in_(supplementCompanyIds),
                PaymentSupplementFixedData.customer_id == supplementCustomerId,
                PaymentSupplement.subsidiary_id.in_(supplementSubsidiaryIds),
                PaymentSupplement.object_status_id.in_ ([PaymentSupplementStatus.TIMBRADO.value, PaymentSupplementStatus.CANCELADO.value]),
            )

            if start_date is not None and end_date is not None:
                query = query.where(PaymentSupplementFixedData.pago_fecha_pago.between(start_date, end_date))

            if start_date is not None and end_date is None:
                query = query.where(PaymentSupplementFixedData.pago_fecha_pago >= start_date)

            allValidSupplements = self.session_manager.session.exec(query).all()

            return allValidSupplements
        except Exception as e:
            self.logger.error(f"\nError at get_supplements_for_cancelation_with_substitution: {str(e)}\n")
            return {"error": str(e)}

    def cancelation_request_without_substitution(self, payment_supplement_id, context):
        try:
            ENV_CANCELACION_object_status_id = PaymentSupplementStatus.ENV_CANCELACION.value

            foundPaymentSupplement = self.session_manager.session.query(PaymentSupplement).filter(PaymentSupplement.payment_supplement_id == payment_supplement_id).one_or_none()

            if foundPaymentSupplement is None:
                return {"error": f"Payment Supplement with id {payment_supplement_id} not found"}

            foundPaymentSupplement.object_status_id = ENV_CANCELACION_object_status_id
            foundPaymentSupplement.updated_at = pendulum.now(TZ)

            self.session_manager.session.add(foundPaymentSupplement)

            return 1
        except Exception as e:
            self.logger.error(f"\nError at cancelation_request_without_substitution: {str(e)}\n")
            return {"error": str(e)}

    def cancelation_request_with_substitution(self, payment_supplement_id, subsitute_payment_supplement_id, context):
        try:
            ENV_CANCELACION_object_status_id = PaymentSupplementStatus.ENV_CANCELACION.value
            PENDIENTE_DE_TIMBRAR_object_status_id = PaymentSupplementStatus.PENDIENTE_DE_TIMBRAR.value
            GENERICO_ACTIVO_object_status_id = Generico.ACTIVO.value

            COMPLEMENTO_DE_PAGO_cat_document_type_id = CatDocumentTypes.COMPLEMENTO_DE_PAGO.value

            foundPaymentSupplement = self.session_manager.session.query(PaymentSupplement).filter(PaymentSupplement.payment_supplement_id == payment_supplement_id).one_or_none()

            if foundPaymentSupplement is None:
                return {"error": f"Payment Supplement with id {payment_supplement_id} not found"}

            foundSubstitutePaymentSupplement = self.session_manager.session.query(PaymentSupplement).filter(PaymentSupplement.payment_supplement_id == subsitute_payment_supplement_id).one_or_none()

            if foundSubstitutePaymentSupplement is None:
                return {"error": f"Substitute Payment Supplement with id {subsitute_payment_supplement_id} not found"}

            foundPaymentSupplement.object_status_id = ENV_CANCELACION_object_status_id
            foundPaymentSupplement.updated_at = pendulum.now(TZ)

            foundSubstitutePaymentSupplement.updated_at = pendulum.now(TZ)

            newCFDIRelationship = CfdisRelationship(
                cfdi_relationship_id=uuid7(),
                document_id=foundSubstitutePaymentSupplement.payment_supplement_id,
                related_document_id=foundPaymentSupplement.payment_supplement_id,
                cat_document_type_id=COMPLEMENTO_DE_PAGO_cat_document_type_id,
                date=pendulum.now(TZ),
                object_status_id=GENERICO_ACTIVO_object_status_id,
                is_cancellation=True,
                created_by=context.get("email", None),
            )

            self.session_manager.session.add(newCFDIRelationship)
            self.session_manager.session.add(foundPaymentSupplement)
            self.session_manager.session.add(foundSubstitutePaymentSupplement)

            return 1
        except Exception as e:
            self.logger.error(f"\nError at cancelation_request_with_substitution: {str(e)}\n")
            return {"error": str(e)}

    def _query_customer_data(self, customer_id, subsidiary_id):
        """Query customer data with all necessary joins."""
        foundCustomer = self.session_manager.session.query(
            Customers.customer_id,
            Customers.short_name,
            Customers.name,
            Customers.long_name,
            Customers.rfc,
            Customers.zip_code,
            Customers.subsidiary_id,
            CatRegimenfiscalSat.regimenfiscal_sat,
            CustomerAccounts.account_sap.label("cie_sap")
        ).join(
            CustomerNamesPreferences, CustomerNamesPreferences.customer_id == Customers.customer_id, isouter=True
        ).join(
            CustomerNames, CustomerNames.customer_name_id == CustomerNamesPreferences.customer_name_id, isouter=True
        ).join(
            CustomerNameRegimenFiscal, CustomerNameRegimenFiscal.customer_name_id == CustomerNames.customer_name_id, isouter=True
        ).join(
            CatRegimenfiscalSat, CatRegimenfiscalSat.cat_regimenfiscal_sat_id == CustomerNameRegimenFiscal.cat_regimenfiscal_sat_id, isouter=True
        ).join(
            CustomerAccounts, CustomerAccounts.customer_id == Customers.customer_id, isouter=True
        ).filter(Customers.customer_id == customer_id, CustomerNamesPreferences.subsidiary_id == subsidiary_id).one_or_none()
        
        if foundCustomer is None:
            return {"error": f"Customer or CustomerNamesPreference with id {customer_id} and subsidiary_id {subsidiary_id} not found"}
        return foundCustomer

    def _query_subsidiary_data(self, subsidiary_id):
        """Query subsidiary data."""
        foundSubsidiary = self.session_manager.session.query(Subsidiaries).filter(
            Subsidiaries.subsidiary_id == subsidiary_id
        ).one_or_none()
        
        if foundSubsidiary is None:
            return {"error": f"Subsidiary with id {subsidiary_id} not found"}
        return foundSubsidiary

    def _query_company_data(self, company_id):
        """Query company data with all necessary joins."""
        foundCompany = self.session_manager.session.query(
            Company.company_id,
            Company.zip_code,
            Company.ri,
            CompanyNames.rfc,
            CatRegimenfiscalSat.regimenfiscal_sat,
        ).join(
            CompanyNames, CompanyNames.company_id == Company.company_id, isouter=True
        ).join(
            CompanyNamesRegimen, CompanyNamesRegimen.company_name_id == CompanyNames.company_name_id, isouter=True
        ).join(
            CatRegimenfiscalSat, CatRegimenfiscalSat.cat_regimenfiscal_sat_id == CompanyNamesRegimen.cat_regimenfiscal_sat_id, isouter=True
        ).filter(Company.company_id == company_id).one_or_none()
        
        if foundCompany is None:
            return {"error": f"Company with id {company_id} not found"}
        return foundCompany

    def _query_last_payment_data(self, lastPaymentId):
        """Query last payment data with all necessary joins."""
        foundLastPayment = self.session_manager.session.query(
            Payment.payment_id,
            Payment.total_amount,
            BankDeposit.total_amount.label("bank_deposit_total_amount"),
            BankDeposit.exchange_type,
            BankDeposit.operation_number,
            BankDeposit.cat_formapago_sat_id,
            BankDeposit.cat_banking_institution_id,
            BankDeposit.bank_link,
            BankDeposit.bank_account,
            BankDeposit.created_at.label("bank_deposit_created_at"),
            CatFormaPagoSat.formapago_sat.label("forma_pago"),
            CatMonedaSat.cat_moneda_sat_id.label("curreny_id"),
            CatMonedaSat.short_name.label("currency_short_name"),
        ).join(
            BankDeposit, BankDeposit.bank_deposit_id == Payment.bank_deposit_id, isouter=True
        ).join(
            CatFormaPagoSat, CatFormaPagoSat.cat_formapago_sat_id == Payment.cat_formapago_sat_id, isouter=True
        ).join(
            CatMonedaSat, CatMonedaSat.cat_moneda_sat_id == Payment.cat_moneda_sat_id, isouter=True
        ).filter(Payment.payment_id == lastPaymentId).one_or_none()
        
        if foundLastPayment is None:
            return {"error": f"Payment with id {lastPaymentId} not found"}
        return foundLastPayment

    def _query_last_invoice_data(self, lastInvoiceId):
        """Query last invoice data with all necessary joins."""
        foundLastInvoice = self.session_manager.session.query(
            Invoice.invoice_id,
            Invoice.subsidiary_id,
            Invoice.company_id,
            Invoice.customer_id,
            Invoice.iva_amount,
            Invoice.total,
            Invoice.subtotal,
            Invoice.date_invoice,
            Invoice.cat_moneda_sat_id,
            InvoiceFixData.formatted_folio.label("invoice_folio"),
            InvoiceFixData.customer_address_id,
            InvoiceFixData.customer_name_id,
            CatZips.zip_code,
            CustomerNames.rfc
        ).join(
            InvoiceFixData, Invoice.invoice_id == InvoiceFixData.invoice_id, isouter=True
        ).join(
            CustomerAddress, CustomerAddress.customer_address_id == InvoiceFixData.customer_address_id, isouter=True
        ).join(
            CatZips, CatZips.cat_zip_id == CustomerAddress.cat_zip_id, isouter=True
        ).join(
            CustomerNames, CustomerNames.customer_name_id == InvoiceFixData.customer_name_id, isouter=True
        ).filter(Invoice.invoice_id == lastInvoiceId).one_or_none()
        
        if foundLastInvoice is None:
            return {"error": f"Last invoice with id {lastInvoiceId} not found"}
        return foundLastInvoice

    def _validate_payment_supplement_entities(self, foundCustomer, foundSubsidiary, foundCompany, foundLastPayment, foundLastInvoice, 
                                           foundLastPaymentInvoice, foundSubsidiariesCompanies, customer_id, subsidiary_id, 
                                           company_id, lastPaymentId, lastInvoiceId):
        """Validate all required entities exist and have required data."""
        if foundLastPayment.bank_deposit_total_amount is None:
            return {"error": f"Bank Deposit Total Amount is zero or missing in Last Payment with id {lastPaymentId}"}
        
        if foundLastPayment.cat_banking_institution_id is None:
            return {"error": f"Cat Banking Institution ID is missing in Last Payment with id {lastPaymentId}"}
        
        if foundLastPaymentInvoice is None:
            return {"error": f"Payment Invoice with payment_id {lastPaymentId} and invoice_id {lastInvoiceId} not found"}
        
        if foundSubsidiariesCompanies is None:
            return {"error": f"Subsidiary Companies with id {subsidiary_id} and {company_id} not found"}
        
        return None

    def _get_customer_sat_info(self, customer, company):
        """Get customer SAT information."""
        if customer.rfc == "XAXX010101000":
            return [company.regimenfiscal_sat, company.zip_code]
        return [customer.regimenfiscal_sat, customer.zip_code]

    def _create_payment_supplement_data_banking(self, foundLastPayment, pago_rfc_emisor_cta_ben, created_by_email):
        """Create PaymentSupplementDataBanking entity."""
        return PaymentSupplementDataBanking(
            payment_supplement_data_banking_id=uuid7(),
            cat_banking_institution_id=foundLastPayment.cat_banking_institution_id or None,
            pago_cta_ordenante=sanitize_alphanumeric(foundLastPayment.bank_link or None),
            pago_cta_beneficiario=sanitize_alphanumeric(foundLastPayment.bank_account or None) if pago_rfc_emisor_cta_ben else None,
            created_by=created_by_email,
            created_at=pendulum.now(TZ)
        )

    def _create_payment_supplement(self, new_payment_supplement_id, data_banking, foundLastPayment, 
                                 foundLastPaymentInvoice, subsidiary_id, created_by_email):
        """Create PaymentSupplement entity."""
        return PaymentSupplement(
            payment_supplement_id=new_payment_supplement_id,
            payment_supplement_data_banking_id=data_banking.payment_supplement_data_banking_id,
            folio=None,
            subsidiary_id=subsidiary_id,
            payment_id=foundLastPayment.payment_id or None, 
            object_status_id=PaymentSupplementStatus.CREADO.value,
            payment_supplement_year=pendulum.now(TZ).year,
            payment_operation_number=foundLastPayment.operation_number or None,
            payment_amount=foundLastPayment.total_amount,
            payment_exchange_rate=foundLastPayment.exchange_type or foundLastPaymentInvoice.exchange_rate,
            payment_currency=foundLastPayment.currency_short_name or None,
            cat_moneda_sat_id=foundLastPayment.curreny_id or None,
            payment_forma_pago=foundLastPayment.forma_pago or None,
            cat_formapago_sat_id=foundLastPayment.cat_formapago_sat_id or None,
            created_by=created_by_email,
            created_at=pendulum.now(TZ)
        )

    def _create_payment_supplement_fixed_data(self, new_payment_supplement_id, foundCompany, foundLastPayment,
                                            foundLastInvoice, foundSubsidiariesCompanies, foundCatInvoiceOuterId,
                                            foundCustomer, regimen_fiscal_receptor, domicilio_fiscal_receptor,
                                            company_id, customer_id, created_by_email):
        """Create PaymentSupplementFixedData entity."""
        return PaymentSupplementFixedData(
            payment_supplement_fixed_data_id=uuid7(),
            payment_supplement_id=new_payment_supplement_id,
            formatted_folio=None,
            company_id=company_id,
            company_zip_code=foundCompany.zip_code or None,
            regimen_fiscal_emisor=foundCompany.regimenfiscal_sat or None,
            rfc_emisor_cuenta_ordenante=None,
            pago_fecha_pago=foundLastPayment.bank_deposit_created_at or None,
            rfc_receptor=foundLastInvoice.rfc or None,
            customer_id=customer_id,
            customer_name_id=foundLastInvoice.customer_name_id or None,
            customer_address_id=foundLastInvoice.customer_address_id or None,
            ri=foundCompany.ri or None,
            id_direccion_emision=foundSubsidiariesCompanies.emission_address_number or None,
            id_externo_receptor=foundCatInvoiceOuterId or foundCustomer.cie_sap,
            receptor_short_name=foundCustomer.short_name or None,
            receptor_name=foundCustomer.name or None,
            regimen_fiscal_receptor=regimen_fiscal_receptor,
            domicilio_fiscal_receptor=domicilio_fiscal_receptor,
            created_by=created_by_email,
            created_at=pendulum.now(TZ)
        )

    def _create_payment_supplement_total_taxes(self, new_payment_supplement_id, created_by_email):
        """Create PaymentSupplementTotalTaxes entity."""
        return PaymentSupplementTotalTaxes(
            payment_supplement_total_taxes_id=uuid7(),
            payment_supplement_id=new_payment_supplement_id,
            created_by=created_by_email,
            created_at=pendulum.now(TZ),
            total_base_iva_exento=0,
            total_impuesto_iva_cero=0,
            total_base_iva_cero=0,
            total_impuesto_iva_8=0,
            total_base_iva_8=0,
            total_impuesto_iva_16=0,
            total_base_iva_16=0,
            total_retenciones_ieps=0,
            total_retenciones_isr=0,
            total_retenciones_iva=0,
        )

    def _create_payment_supplement_group(self, new_payment_supplement_id, foundLastPayment, created_by_email):
        """Create PaymentSupplementGroup entity if needed."""
        seq_repo = SequenceRepository()
        return PaymentSupplementGroup(
            payment_supplement_group_id=uuid7(),
            payment_supplement_id=new_payment_supplement_id,
            group_number=seq_repo.get_nextval(PAYMENT_SUPPLEMENT_GROUP_COUNTER),
            payment_id=foundLastPayment.payment_id or None,
            created_at=pendulum.now(TZ),
            created_by=created_by_email,
        )

    def _create_payment_supplement_entities(self, new_payment_supplement_id, foundLastPayment, foundLastPaymentInvoice, 
                                          foundCompany, foundLastInvoice, foundSubsidiariesCompanies, foundCatInvoiceOuterId,
                                          foundCustomer, regimen_fiscal_receptor, domicilio_fiscal_receptor,
                                          subsidiary_id, company_id, customer_id, created_by_email, pago_rfc_emisor_cta_ben,
                                          dont_create_supplement_group):
        """Create payment supplement entities."""
        new_payment_supplement_data_banking = self._create_payment_supplement_data_banking(
            foundLastPayment, pago_rfc_emisor_cta_ben, created_by_email
        )

        new_payment_supplement = self._create_payment_supplement(
            new_payment_supplement_id, new_payment_supplement_data_banking, foundLastPayment, 
            foundLastPaymentInvoice, subsidiary_id, created_by_email
        )

        new_payment_supplement_fixed_data = self._create_payment_supplement_fixed_data(
            new_payment_supplement_id, foundCompany, foundLastPayment, foundLastInvoice, 
            foundSubsidiariesCompanies, foundCatInvoiceOuterId, foundCustomer, 
            regimen_fiscal_receptor, domicilio_fiscal_receptor, company_id, customer_id, created_by_email
        )

        new_payment_supplement_total_taxes = self._create_payment_supplement_total_taxes(
            new_payment_supplement_id, created_by_email
        )

        new_payment_supplement_group = None
        if not dont_create_supplement_group:
            new_payment_supplement_group = self._create_payment_supplement_group(
                new_payment_supplement_id, foundLastPayment, created_by_email
            )

        return (new_payment_supplement_data_banking, new_payment_supplement, new_payment_supplement_fixed_data,
                new_payment_supplement_total_taxes, new_payment_supplement_group)

    def _process_single_payment(self, payment, new_payment_supplement_id, new_payment_supplement_data_banking,
                               foundSubsidiary, created_by_email, dont_create_supplement_group, new_payment_supplement_total_taxes):
        """Process a single payment and return complement data."""
        payment_id = payment.get("payment_id", None)
        if payment_id is None:
            raise Exception("Payment ID not found in payment")

        BankDepositCatMonedaSat = aliased(CatMonedaSat)
        
        foundPayment = self.session_manager.session.query(
                Payment.payment_id,
                Payment.customer_id,
                Payment.subsidiary_id,
                Payment.company_id,
                Payment.total_amount,
                Payment.subtotal_amount,
                Payment.cat_tax_id,
                Payment.tax_amount,
                Payment.bank_account,
                Payment.bank_link,
                Payment.serial_number,
                Payment.cat_formapago_sat_id,
                Payment.cat_banking_institution_id,
                Payment.cat_moneda_sat_id,
                Payment.reference_bankfeed,
                Payment.object_status_id,
                Payment.payment_date,
                Payment.bank_deposit_id,
                Payment.cat_concept_payment_id,
                Payment.balance,
                BankDeposit.total_amount.label("bank_deposit_total_amount"),
                BankDeposit.cat_moneda_sat_id.label("bank_deposit_cat_moneda_sat_id"), 
                BankDeposit.exchange_type,
                BankDeposit.operation_number,
                BankDeposit.bank_deposit_date,
                CatFormaPagoSat.formapago_sat.label("forma_pago"),
                CatMonedaSat.short_name.label("currency_short_name"),
                BankDepositCatMonedaSat.short_name.label("bank_deposit_currency_short_name"),
            ).join(
                BankDeposit, BankDeposit.bank_deposit_id == Payment.bank_deposit_id, isouter=True
            ).join(
                CatFormaPagoSat, CatFormaPagoSat.cat_formapago_sat_id == Payment.cat_formapago_sat_id, isouter=True
            ).join(
                CatMonedaSat, CatMonedaSat.cat_moneda_sat_id == Payment.cat_moneda_sat_id, isouter=True
            ).join(
                BankDepositCatMonedaSat, BankDepositCatMonedaSat.cat_moneda_sat_id == BankDeposit.cat_moneda_sat_id, isouter=True
            ).filter(
                Payment.payment_id == payment_id
            ).one_or_none()

        if foundPayment is None:
            raise Exception(f"Payment with id {payment_id} not found")

        if not foundPayment.forma_pago:
            raise Exception(f"Forma Pago not found in Payment with id {foundPayment.payment_id}")

        return self._create_payment_complement(payment, foundPayment, new_payment_supplement_id, 
                                             new_payment_supplement_data_banking, foundSubsidiary,
                                             created_by_email, dont_create_supplement_group, 
                                             new_payment_supplement_total_taxes)

    def _create_payment_complement(self, payment, foundPayment, new_payment_supplement_id, 
                                 new_payment_supplement_data_banking, foundSubsidiary, created_by_email,
                                 dont_create_supplement_group, new_payment_supplement_total_taxes):
        """Create payment complement with all invoice processing."""
        payment_invoices = payment.get("invoices_ids")
        payment_id = foundPayment.payment_id
        
        lastInvoiceId = payment_invoices[len(payment_invoices) - 1].get("invoice_id", None)
        if lastInvoiceId is None:
            raise Exception(f"Invoice ID not found in last invoice in payment {payment_id}")

        foundLastInvoice = self.session_manager.session.query(
            Invoice,
            CatTaxes.objeto_impuesto,
        ).join(
            CatTaxes, CatTaxes.cat_tax_id == Invoice.iva_cat_taxes_id, isouter=True
        ).filter(Invoice.invoice_id == lastInvoiceId).one_or_none()
        
        if foundLastInvoice is None:
            raise Exception(f"Invoice with id {lastInvoiceId} not found")

        foundPaymentInvoiceComplement = self.session_manager.session.query(
            PaymentInvoice
        ).filter(
            PaymentInvoice.payment_id == payment_id,
            PaymentInvoice.invoice_id == lastInvoiceId,
        ).one_or_none()
        
        if foundPaymentInvoiceComplement is None:
            raise Exception(f"REP: Payment Invoice with payment_id {payment_id} and invoice_id {lastInvoiceId} not found")

        self._validate_payment_exchange_rates(foundPayment, foundPaymentInvoiceComplement)

        dont_send_to_multipac = self._check_balance_conditions(payment, payment_invoices, foundPayment)

        complement_taxes, complement = self._create_complement_entities(foundPayment, new_payment_supplement_id,
                                                                       new_payment_supplement_data_banking, foundLastInvoice, 
                                                                       foundPaymentInvoiceComplement, foundSubsidiary, created_by_email)

        docto_rels = self._process_payment_invoices(payment_invoices, payment_id, new_payment_supplement_id,
                                                  complement, complement_taxes, created_by_email, 
                                                  dont_create_supplement_group, new_payment_supplement_total_taxes)

        if len(docto_rels) == 0:
            logger.info(f"No valid invoices found for payment with id {payment_id}")
            return None

        dict_supplement_complement = complement.model_dump(mode="json")
        if dont_create_supplement_group:
            dict_supplement_complement["sap_reference"] = str(foundPayment.reference_bankfeed) or None
        dict_supplement_complement["payment_supplement_complement_taxes"] = complement_taxes.model_dump(mode="json")
        dict_supplement_complement["payment_supplement_docto_rels"] = docto_rels

        return dict_supplement_complement, dont_send_to_multipac

    def _validate_payment_exchange_rates(self, foundPayment, foundPaymentInvoiceComplement):
        """Validate exchange rates for payment and payment invoice."""
        if not foundPayment.exchange_type and not foundPaymentInvoiceComplement.exchange_rate:
            logger.warning(f"REP: No exchange rate found for Payment with id {foundPayment.payment_id} or Payment Invoice Complement with id {foundPaymentInvoiceComplement.payment_invoice_id}")

        if not foundPayment.forma_pago:
            logger.warning(f"REP: No formapago_sat found for CatFormaPagoSat with id {foundPayment.cat_formapago_sat_id} in Payment with id {foundPayment.payment_id}")

    def _check_balance_conditions(self, payment, payment_invoices, foundPayment):
        """Check balance conditions and return dont_send_to_multipac flag."""
        if len([payment]) == 1 and len(payment_invoices) == 1 and foundPayment.balance > 0:
            logger.warning(f"Payment with id {foundPayment.payment_id} has a balance greater than 0, and it's an 1 to 1 application, it will create the DB instances but will not send to Multipac")
            return True
        return False

    def _check_existing_payment_supplement_complements_for_pay_id(self, payment_id):
        """Check if there are existing valid payment supplement complements for a given payment_id and returning a its PAY_ID else return the next sequence value for PAY_ID"""
        existing_complements = self.session_manager.session.query(
            PaymentSupplementComplement.pay_id
        ).filter(
            PaymentSupplementComplement.payment_id == payment_id
        ).all()
        seq_repo = SequenceRepository()

        if existing_complements:
            return existing_complements[0].pay_id

        return seq_repo.get_nextval(PAYMENT_SUPPLEMENT_COMPLEMENT_COUNTER)

    def _create_complement_entities(self, foundPayment, new_payment_supplement_id, new_payment_supplement_data_banking, 
                                  foundLastInvoice, foundPaymentInvoiceComplement, foundSubsidiary, created_by_email):
        """Create complement entities."""
        new_payment_supplement_complement_taxes = PaymentSupplementTaxes(
            payment_supplement_tax_id=uuid7(),
            payment_supplement_id=new_payment_supplement_id,
            cat_tax_id=foundPayment.cat_tax_id or None,
            created_by=created_by_email,
            created_at=pendulum.now(TZ),
            base=Decimal("0"),
            importe=Decimal("0"),
            codigo_multiple="TrasladoP"
        )

        new_payment_supplement_complement = PaymentSupplementComplement(
            payment_supplement_complement_id=uuid7(),
            payment_supplement_id=new_payment_supplement_id,
            payment_supplement_data_banking_id=new_payment_supplement_data_banking.payment_supplement_data_banking_id,
            payment_supplement_tax_id=new_payment_supplement_complement_taxes.payment_supplement_tax_id,
            payment_id=foundPayment.payment_id or None,
            payment_forma_pago=foundPayment.forma_pago or None,
            cat_formapago_sat_id=foundPayment.cat_formapago_sat_id or None,
            pago_fecha_pago=foundPayment.bank_deposit_date or foundPayment.payment_date,
            payment_currency=foundPayment.bank_deposit_currency_short_name if foundSubsidiary.name == "NACIONAL" else foundPayment.currency_short_name,
            payment_exchange_rate=foundPayment.exchange_type or foundPaymentInvoiceComplement.exchange_rate,
            payment_pago_monto=foundPaymentInvoiceComplement.amount_total,
            payment_operation_number=foundPayment.operation_number or None,
            payment_objeto_imp_dr=foundLastInvoice.objeto_impuesto or None,
            pay_id=self._check_existing_payment_supplement_complements_for_pay_id(foundPayment.payment_id),
            created_by=created_by_email,
            created_at=pendulum.now(TZ)
        )

        self.session_manager.session.add(new_payment_supplement_complement_taxes)
        self.session_manager.session.flush()
        self.session_manager.session.add(new_payment_supplement_complement)

        return new_payment_supplement_complement_taxes, new_payment_supplement_complement

    def _process_payment_invoices(self, payment_invoices, payment_id, new_payment_supplement_id, complement, 
                                complement_taxes, created_by_email, dont_create_supplement_group, new_payment_supplement_total_taxes):
        """Process all invoices for a payment."""
        payment_supplement_complement_docto_rels = []

        for invoice in payment_invoices:
            docto_rel = self._process_single_invoice(invoice, payment_id, new_payment_supplement_id, complement,
                                                   complement_taxes, created_by_email, dont_create_supplement_group,
                                                   new_payment_supplement_total_taxes)
            if docto_rel:
                payment_supplement_complement_docto_rels.append(docto_rel)

        return payment_supplement_complement_docto_rels

    def _process_single_invoice(self, invoice, payment_id, new_payment_supplement_id, complement, complement_taxes, 
                              created_by_email, dont_create_supplement_group, new_payment_supplement_total_taxes):
        """Process a single invoice."""
        invoice_id = invoice.get("invoice_id", None)
        if invoice_id is None:
            raise Exception("Invoice ID not found in invoice")

        invoice_valid_status = [Facturas.PAGADA.value, Facturas.PAGADA_PARCIALMENTE.value]

        foundInvoice = self._query_invoice_data(invoice_id)
        if foundInvoice is None:
            raise Exception(f"Invoice with id {invoice_id} not found")

        if not self._is_invoice_valid(foundInvoice, invoice_id, dont_create_supplement_group):
            return None

        foundPaymentInvoice = self._query_payment_invoice_data(invoice_id, payment_id)
        if foundPaymentInvoice is None:
            raise Exception(f"Payment Invoice with invoice_id: {invoice_id} and payment_id: {payment_id} not found")

        docto_rel_data = self._create_docto_rel_data(foundInvoice, foundPaymentInvoice, invoice_id, payment_id,
                                                   new_payment_supplement_id, complement, created_by_email,
                                                   complement_taxes, new_payment_supplement_total_taxes)

        return docto_rel_data

    def _query_invoice_data(self, invoice_id):
        """Query invoice data with all necessary joins."""
        return self.session_manager.session.query(
            Invoice.invoice_id,
            Invoice.subsidiary_id,
            Invoice.customer_id,
            Invoice.company_id,
            Invoice.total,
            Invoice.subtotal,
            Invoice.iva_amount,
            Invoice.cat_moneda_sat_id,
            Invoice.cat_serie_id,
            Invoice.cat_metodopago_sat_id,
            Invoice.iva_cat_taxes_id,
            Invoice.date_invoice,
            Invoice.object_status_id,
            Invoice.folio,
            InvoiceFixData.formatted_folio.label("invoice_folio"),
            CatSeries.short_name.label("serie"),
            CatTaxes.objeto_impuesto,
            CatMetodoPagoSat.short_name.label("metodo_pago"),
            CatMonedaSat.short_name.label("currency_short_name"),
            ElectronicPostmark.uuid_postmark.label("invoice_uuid_sat"),
        ).join(
            InvoiceFixData, InvoiceFixData.invoice_id == Invoice.invoice_id, isouter=True
        ).join(
            CatSeries, CatSeries.cat_serie_id == Invoice.cat_serie_id, isouter=True
        ).join(
            CatTaxes, CatTaxes.cat_tax_id == Invoice.iva_cat_taxes_id, isouter=True
        ).join(
            CatMetodoPagoSat, CatMetodoPagoSat.cat_metodopago_sat_id == Invoice.cat_metodopago_sat_id, isouter=True
        ).join(
            CatMonedaSat, CatMonedaSat.cat_moneda_sat_id == Invoice.cat_moneda_sat_id, isouter=True
        ).join(
            ElectronicPostmark, ElectronicPostmark.cfdi_id == Invoice.invoice_id, isouter=True
        ).filter(Invoice.invoice_id == invoice_id).one_or_none()

    def _is_invoice_valid(self, foundInvoice, invoice_id, dont_create_supplement_group):
        """Validate if invoice is valid for processing."""
        invoice_valid_status = [Facturas.PAGADA.value, Facturas.PAGADA_PARCIALMENTE.value]
        
        if str(foundInvoice.cat_metodopago_sat_id) != CatMetodoPagoSatIds.PPD.value and not dont_create_supplement_group:
            logger.info(f"Invoice with id {invoice_id} has a payment method different from PPD, skipping...")
            return False

        if str(foundInvoice.object_status_id) not in invoice_valid_status:
            logger.info(f"Invoice with id {invoice_id} has a status different from PAGADA or PAGADA PARCIALMENTE, skipping...")
            return False

        return True

    def _query_payment_invoice_data(self, invoice_id, payment_id):
        """Query payment invoice data."""
        return self.session_manager.session.query(PaymentInvoice).filter(
            PaymentInvoice.invoice_id == invoice_id,
            PaymentInvoice.payment_id == payment_id
        ).one_or_none()

    def _create_docto_rel_data(self, foundInvoice, foundPaymentInvoice, invoice_id, payment_id, new_payment_supplement_id,
                             complement, created_by_email, complement_taxes, new_payment_supplement_total_taxes):
        """Create document relation data."""
        docto_rel_calculations = self._calculate_docto_rel_amounts(foundInvoice, foundPaymentInvoice, invoice_id)
        
        new_payment_supplement_doctorel_taxes = PaymentSupplementTaxes(
            payment_supplement_tax_id=uuid7(),
            payment_supplement_id=new_payment_supplement_id,
            cat_tax_id=foundInvoice.iva_cat_taxes_id or None,
            created_by=created_by_email,
            created_at=pendulum.now(TZ),
            base=foundPaymentInvoice.amount_related,
            importe=foundPaymentInvoice.amount_tax,
            codigo_multiple="TrasladoDR"
        )

        new_payment_supplement_docto_rel = PaymentSupplementDoctoRel(
            payment_supplement_docto_rel_id=uuid7(),
            payment_supplement_complement_id=complement.payment_supplement_complement_id,
            payment_supplement_tax_id=new_payment_supplement_doctorel_taxes.payment_supplement_tax_id,
            payment_supplement_id=new_payment_supplement_id,
            invoice_id=foundInvoice.invoice_id or None,
            folio=str(foundInvoice.folio).split(".")[0] or None,
            serie=foundInvoice.serie or None,
            objeto_impuesto=foundInvoice.objeto_impuesto or None,
            equivalencia=docto_rel_calculations['equivalencia'],
            importe_saldo_insoluto=docto_rel_calculations['importe_saldo_anterior'] - Decimal(foundPaymentInvoice.amount_total),
            importe_pagado=foundPaymentInvoice.amount_total,
            importe_saldo_anterior=docto_rel_calculations['importe_saldo_anterior'],
            parcialidad=docto_rel_calculations['parcialidad'],
            metodo_pago=foundInvoice.metodo_pago or None,
            cat_metodopago_sat_id=foundInvoice.cat_metodopago_sat_id,
            moneda=foundInvoice.currency_short_name or None,
            cat_moneda_sat_id=foundInvoice.cat_moneda_sat_id or None,
            uuid_docto_rel=foundInvoice.invoice_uuid_sat or None,
            created_by=created_by_email,
            created_at=pendulum.now(TZ)
        )

        self._add_to_complement_taxes(complement_taxes, new_payment_supplement_doctorel_taxes.base, 
                                    new_payment_supplement_doctorel_taxes.importe)
        self._add_to_total_taxes(new_payment_supplement_total_taxes, foundInvoice.iva_cat_taxes_id, 
                               new_payment_supplement_doctorel_taxes.base, new_payment_supplement_doctorel_taxes.importe)

        self.session_manager.session.add(new_payment_supplement_doctorel_taxes)
        self.session_manager.session.flush()
        self.session_manager.session.add(new_payment_supplement_docto_rel)
        self.session_manager.session.flush()

        dict_docto_rel = new_payment_supplement_docto_rel.model_dump(mode="json")
        dict_docto_rel["payment_supplement_docto_rel_taxes"] = new_payment_supplement_doctorel_taxes.model_dump(mode="json")
        
        return dict_docto_rel

    def _calculate_docto_rel_amounts(self, foundInvoice, foundPaymentInvoice, invoice_id):
        """Calculate amounts for document relations."""
        allActiveDoctoRels = self.session_manager.session.query(
            PaymentSupplementDoctoRel.parcialidad,
            PaymentSupplementDoctoRel.importe_pagado,
            PaymentSupplement.object_status_id
        ).join(
            PaymentSupplement, PaymentSupplement.payment_supplement_id == PaymentSupplementDoctoRel.payment_supplement_id, isouter=True
        ).filter(
            PaymentSupplementDoctoRel.invoice_id == invoice_id,
            PaymentSupplement.object_status_id != PaymentSupplementStatus.CANCELADO.value,
        ).all()

        allActiveDoctoRelsForParcialidad = self.session_manager.session.query(
            PaymentSupplementDoctoRel.parcialidad,
            CatStatus.name.label("status")
        ).join(
            PaymentSupplement, PaymentSupplement.payment_supplement_id == PaymentSupplementDoctoRel.payment_supplement_id, isouter=True
        ).join(
            ObjectStatus, ObjectStatus.object_status_id == PaymentSupplement.object_status_id, isouter=True
        ).join(
            CatStatus, CatStatus.cat_status_id == ObjectStatus.cat_status_id, isouter=True
        ).filter(
            PaymentSupplementDoctoRel.invoice_id == invoice_id,
            PaymentSupplement.object_status_id.notin_([PaymentSupplementStatus.CANCELADO.value, PaymentSupplementStatus.TIMBRADO.value, PaymentSupplementStatus.ENV_CANCELACION.value]),
        ).all()

        importe_saldo_anterior = Decimal(foundInvoice.total)
        for doctoRel in allActiveDoctoRels:
            importe_saldo_anterior = importe_saldo_anterior - Decimal(doctoRel.importe_pagado)

        parcialidad = 1
        if len(allActiveDoctoRelsForParcialidad) > 0:
            parcialidad = len(allActiveDoctoRelsForParcialidad) + 1

        equivalencia = 1
        if hasattr(foundPaymentInvoice, 'exchange_rate') and foundPaymentInvoice.exchange_rate is not None:
            if foundInvoice.currency_short_name != "MXN":
                equivalencia_str = str(foundPaymentInvoice.exchange_rate)
                if "." in equivalencia_str:
                    equivalencia = Decimal(foundPaymentInvoice.exchange_rate)
                else:
                    equivalencia = int(foundPaymentInvoice.exchange_rate)

        return {
            'importe_saldo_anterior': importe_saldo_anterior,
            'parcialidad': parcialidad,
            'equivalencia': equivalencia
        }

    def _add_to_complement_taxes(self, complement_taxes, base, importe):
        """Add to complement taxes."""
        if base is None:
            base = Decimal("0")
        if importe is None:
            importe = Decimal("0")
        complement_taxes.base += Decimal(base)
        complement_taxes.importe += Decimal(importe)

    def _add_to_total_taxes(self, total_taxes, cat_taxes_id, base, importe):
        """Add to total taxes based on tax category."""
        IVA0CatTaxesId = CatTaxesIds.IVA0.value
        IVA8CatTaxesId = CatTaxesIds.IVA8.value
        IVA16CatTaxesId = CatTaxesIds.IVA16.value
        
        str_cat_taxes_id = str(cat_taxes_id)
        
        if str_cat_taxes_id == IVA0CatTaxesId:
            total_taxes.total_base_iva_cero += base
            total_taxes.total_impuesto_iva_cero += importe
        elif str_cat_taxes_id == IVA8CatTaxesId:
            total_taxes.total_base_iva_8 += base
            total_taxes.total_impuesto_iva_8 += importe
        elif str_cat_taxes_id == IVA16CatTaxesId:
            total_taxes.total_base_iva_16 += base
            total_taxes.total_impuesto_iva_16 += importe

    def create_payment_supplement(self, payments, customer_id, subsidiary_id, company_id, context, dont_create_supplement_group=False):
        try:
            dont_send_to_multipac = False

            # Query all required entities
            foundCustomer = self._query_customer_data(customer_id, subsidiary_id)
            if "error" in foundCustomer:
                return foundCustomer

            foundSubsidiary = self._query_subsidiary_data(subsidiary_id)
            if "error" in foundSubsidiary:
                return foundSubsidiary

            foundCompany = self._query_company_data(company_id)
            if "error" in foundCompany:
                return foundCompany

            # Get last payment and invoice IDs
            lastPaymentId = payments[len(payments) - 1].get("payment_id", None)
            if lastPaymentId is None:
                return {"error": "Payment ID not found in last payment"}

            foundLastPayment = self._query_last_payment_data(lastPaymentId)
            if "error" in foundLastPayment:
                return foundLastPayment

            lastPaymentInvoices = payments[len(payments) - 1].get("invoices_ids", None)
            if lastPaymentInvoices is None:
                return {"error": "Payment Invoices not found in last payment"}

            lastInvoiceId = lastPaymentInvoices[len(lastPaymentInvoices) - 1].get("invoice_id", None)
            if lastInvoiceId is None:
                return {"error": "Invoice ID not found in last payment"}

            foundLastInvoice = self._query_last_invoice_data(lastInvoiceId)
            if "error" in foundLastInvoice:
                return foundLastInvoice

            foundLastPaymentInvoice = self.session_manager.session.query(
                PaymentInvoice
            ).filter(
                PaymentInvoice.payment_id == lastPaymentId,
                PaymentInvoice.invoice_id == lastInvoiceId,
            ).one_or_none()

            foundCatInvoiceOuterId = self.session_manager.session.query(
                CatInvoicesOuterId.cat_invoice_outer_id_id
            ).filter(
                CatInvoicesOuterId.company_id == company_id,
                CatInvoicesOuterId.customer_id == customer_id,
            ).one_or_none()

            if foundCatInvoiceOuterId is not None:
                foundCatInvoiceOuterId = foundCatInvoiceOuterId.cat_invoice_outer_id_id

            foundSubsidiariesCompanies = self.session_manager.session.query(
                SubsidiaryCompanies
            ).filter(
                SubsidiaryCompanies.subsidiary_id == subsidiary_id,
                SubsidiaryCompanies.company_id == company_id,
            ).one_or_none()

            # Validate all entities
            validation_error = self._validate_payment_supplement_entities(
                foundCustomer, foundSubsidiary, foundCompany, foundLastPayment, foundLastInvoice, 
                foundLastPaymentInvoice, foundSubsidiariesCompanies, customer_id, subsidiary_id, 
                company_id, lastPaymentId, lastInvoiceId
            )
            if validation_error:
                return validation_error

            # Initialize data structures
            json_data = {
                "payment_supplement_complements": [],
                "payment_supplement_total_taxes": None,
                "payment_supplement_fixed_data": None,
                "payment_supplement_data_banking": None,
                "payment_supplement": None,
                "payment_supplement_group": None,
            }

            created_by_email = context.get("email", None)
            if created_by_email is None:
                raise Exception("Email not found in context")

            new_payment_supplement_id = uuid7()

            # Get customer SAT info
            regimen_fiscal_receptor, domicilio_fiscal_receptor = self._get_customer_sat_info(foundCustomer, foundCompany)
            if regimen_fiscal_receptor is None or domicilio_fiscal_receptor is None:
                return {"error": f"Customer SAT Info not found in Customer with id {customer_id} and Company with id {company_id}"}

            PaymentSupplementDocumentType = CatDocumentTypes.COMPLEMENTO_DE_PAGO.value

            # Validate exchange rates and forma_pago
            if not foundLastPayment.exchange_type and not foundLastPaymentInvoice.exchange_rate:
                logger.warning(f"REP: No exchange rate found for LastPayment with id {foundLastPayment.payment_id} or LastPaymentInvoice with id {foundLastPaymentInvoice.payment_invoice_id}")

            if not foundLastPayment.forma_pago:
                raise Exception(f"REP: Forma Pago not found in Last Payment with id {foundLastPayment.payment_id}")

            pago_rfc_emisor_cta_ben = ""

            # Create payment supplement entities
            (new_payment_supplement_data_banking, new_payment_supplement, new_payment_supplement_fixed_data,
             new_payment_supplement_total_taxes, new_payment_supplement_group) = self._create_payment_supplement_entities(
                new_payment_supplement_id, foundLastPayment, foundLastPaymentInvoice, 
                foundCompany, foundLastInvoice, foundSubsidiariesCompanies, foundCatInvoiceOuterId,
                foundCustomer, regimen_fiscal_receptor, domicilio_fiscal_receptor,
                subsidiary_id, company_id, customer_id, created_by_email, pago_rfc_emisor_cta_ben,
                dont_create_supplement_group
            )

            # Save initial entities
            self.session_manager.session.add(new_payment_supplement_data_banking)
            self.session_manager.session.flush()
            self.session_manager.session.add(new_payment_supplement)
            self.session_manager.session.add(new_payment_supplement_fixed_data)
            self.session_manager.session.flush()
            if new_payment_supplement_group is not None:
                self.session_manager.session.add(new_payment_supplement_group)

            # Set json_data base values
            json_data["payment_supplement"] = new_payment_supplement.model_dump(mode="json")
            json_data["payment_supplement_fixed_data"] = new_payment_supplement_fixed_data.model_dump(mode="json")
            json_data["payment_supplement_data_banking"] = new_payment_supplement_data_banking.model_dump(mode="json")
            if new_payment_supplement_group is not None:
                json_data["payment_supplement_group"] = new_payment_supplement_group.model_dump(mode="json")

            # Process payments
            for payment in payments:
                result = self._process_single_payment(payment, new_payment_supplement_id, 
                                                    new_payment_supplement_data_banking, foundSubsidiary, 
                                                    created_by_email, dont_create_supplement_group, 
                                                    new_payment_supplement_total_taxes)
                if result:
                    dict_supplement_complement, payment_dont_send = result
                    if payment_dont_send:
                        dont_send_to_multipac = True
                    json_data["payment_supplement_complements"].append(dict_supplement_complement)

            if len(json_data["payment_supplement_complements"]) == 0:
                raise Exception("No valid payment supplements created")

            # Finalize
            self.session_manager.session.add(new_payment_supplement_total_taxes)
            json_data["payment_supplement_total_taxes"] = new_payment_supplement_total_taxes.model_dump(mode="json")

            if not dont_create_supplement_group:
                new_electronic_postmark = ElectronicPostmark(
                    electronic_postmark_id=uuid7(),
                    cfdi_id=new_payment_supplement_id,
                    tracking_folio=self.get_next_tracking_folio_electronic_postmark(),
                    cat_document_type_id=PaymentSupplementDocumentType,
                    operation_type="ALTA"
                )
                json_data["electronic_postmark"] = new_electronic_postmark.model_dump(mode="json")

            self.session_manager.session.commit()

            formatted_json_data = deep_type_to_string(json_data)
            json_data_final = self.stringify_dict_items(formatted_json_data)
            json_data_final = {
                **json_data_final,
                "dont_send_to_multipac": dont_send_to_multipac,
            }

            return json_data_final
        except Exception as e:
            self.logger.error(f"\nError at create_payment_supplement REP: {str(e)}\n")
            return {"error": str(e)}

    def update_payment_supplement_by_postmark(self, data, formatted_folio=None):
        try:
            logger.info("REP: Updating Payment Supplement by Postmark")
            payment_supplement_id = data.get("cfdi_id", None)
            if payment_supplement_id is None:
                raise PaymentSupplementError("CFDI ID not found in data")
            folio = data.get("tracking_folio", None)
            if folio is None:
                raise PaymentSupplementError("Folio not found in data")
            error_postmark = data.get("error", None)

            if error_postmark is None and formatted_folio is None:
                raise PaymentSupplementError("Either error or formatted_folio must be provided in data")

            foundPaymentSupplementInstances = self.session_manager.session.query(
                PaymentSupplement,
                PaymentSupplementFixedData,
            ).join(
                PaymentSupplementFixedData, PaymentSupplementFixedData.payment_supplement_id == PaymentSupplement.payment_supplement_id, isouter=True
            ).filter(PaymentSupplement.payment_supplement_id == payment_supplement_id).one_or_none()
            if foundPaymentSupplementInstances is None:
                raise PaymentSupplementError(f"Payment Supplement instances not found with payment supplement id {payment_supplement_id}")

            foundElectronicPostmark = self.session_manager.session.query(
                ElectronicPostmark
            ).filter(ElectronicPostmark.cfdi_id == payment_supplement_id).one_or_none()
            if foundElectronicPostmark is None:
                raise PaymentSupplementError(f"Electronic Postmark with cfdi_id {payment_supplement_id} not found")

            [foundPaymentSupplement, foundPaymentSupplementFixedData] = foundPaymentSupplementInstances

            if foundPaymentSupplement is None:
                raise PaymentSupplementError(f"Payment Supplement with id {payment_supplement_id} not found")
            if foundPaymentSupplementFixedData is None:
                raise PaymentSupplementError(f"Payment Supplement Fixed Data with payment supplement id {payment_supplement_id} not found")

            if not error_postmark:
                foundPaymentSupplement.folio = formatted_folio
            foundPaymentSupplement.object_status_id = PaymentSupplementStatus.TIMBRADO.value if not error_postmark else PaymentSupplementStatus.ERROR.value
            foundPaymentSupplement.updated_at = pendulum.now(TZ)
            foundPaymentSupplement.updated_by = "MULTIPAC" #PENDIENTE CAMBIARLO 

            if not error_postmark:
                foundPaymentSupplementFixedData.formatted_folio = f"CPAZ-{formatted_folio}"
                foundPaymentSupplementFixedData.updated_at = pendulum.now(TZ)
                foundPaymentSupplementFixedData.updated_by = "MULTIPAC" #PENDIENTE CAMBIARLO

            foundElectronicPostmark.document_name = data.get("document_name", foundElectronicPostmark.document_name)
            foundElectronicPostmark.send_date = data.get("send_date", foundElectronicPostmark.send_date)
            foundElectronicPostmark.last_answer_date = data.get("last_answer_date", foundElectronicPostmark.last_answer_date)
            foundElectronicPostmark.error = error_postmark
            foundElectronicPostmark.tracking_folio = folio
            foundElectronicPostmark.uuid_postmark = data.get("uuid_postmark", foundElectronicPostmark.uuid_postmark)
            foundElectronicPostmark.postmark = data.get("postmark", foundElectronicPostmark.postmark)
            foundElectronicPostmark.postmark_date = data.get("postmark_date", foundElectronicPostmark.postmark_date)
            foundElectronicPostmark.country = data.get("country", foundElectronicPostmark.country)
            foundElectronicPostmark.updated_at = pendulum.now(TZ)
            foundElectronicPostmark.updated_by = "MULTIPAC" #PENDIENTE CAMBIARLO

            self.session_manager.session.add(foundPaymentSupplement)
            self.session_manager.session.add(foundPaymentSupplementFixedData)
            self.session_manager.session.add(foundElectronicPostmark)
            self.session_manager.session.commit()
        except Exception as e:
            self.logger.error(f"\nError at update_payment_supplement_by_postmark: {str(e)}\n")
            return {"error": str(e)}

    def update_payment_supplement_to_pending(self, payment_supplement_id, update_only=False):
        try:
            payment_recept = PaymentReceiptRepository(None, self.session_manager)
            foundPaymentSupplement = self.session_manager.session.query(PaymentSupplement).filter(PaymentSupplement.payment_supplement_id == payment_supplement_id).one_or_none()
             
            if foundPaymentSupplement is None:
                return {"error": f"Payment Supplement with id {payment_supplement_id} not found"}

            foundPaymentSupplement.object_status_id = PaymentSupplementStatus.PENDIENTE_DE_TIMBRAR.value
            foundPaymentSupplement.updated_at = pendulum.now(TZ)
            
            if not update_only:
                payment_recept.create_payment_receipt_by_complement(payment_supplement_id)

            self.session_manager.session.add(foundPaymentSupplement)
            self.session_manager.session.commit()
        except Exception as e:
            self.logger.error(f"\nError at update_payment_supplement_to_pending: {str(e)}\n")
            return {"error": str(e)}

    def send_payment_supplement_from_pue_invoice(self, payment_supplement_id, context):
        try:
            email = context.get("email", None)
            if email is None:
                return {"error": "Email not found in context"}

            lastPaymentId = None

            json_data = {
                "payment_supplement_complements": [],
                "payment_supplement_total_taxes": None,
                "payment_supplement_fixed_data": None,
                "payment_supplement_data_banking": None,
                "payment_supplement": None,
                "payment_supplement_group": None,
            }

            foundPaymentSupplementInstances = self.session_manager.session.query(
                PaymentSupplement,
                PaymentSupplementFixedData,
                PaymentSupplementDataBanking,
                PaymentSupplementTotalTaxes,
            ).join(
                PaymentSupplementFixedData, PaymentSupplementFixedData.payment_supplement_id == PaymentSupplement.payment_supplement_id, isouter=True
            ).join(
                PaymentSupplementDataBanking, PaymentSupplementDataBanking.payment_supplement_data_banking_id == PaymentSupplement.payment_supplement_data_banking_id, isouter=True
            ).join(
                PaymentSupplementTotalTaxes, PaymentSupplementTotalTaxes.payment_supplement_id == PaymentSupplement.payment_supplement_id, isouter=True
            ).filter(PaymentSupplement.payment_supplement_id == payment_supplement_id).one_or_none()
            if foundPaymentSupplementInstances is None:
                raise Exception(f"Payment Supplement instances not found with payment supplement id {payment_supplement_id}")
            [foundPaymentSupplement, foundPaymentSupplementFixedData, foundPaymentSupplementDataBanking, foundPaymentSupplementTotalTaxes] = foundPaymentSupplementInstances
            if foundPaymentSupplement is None:
                raise Exception(f"Payment Supplement with id {payment_supplement_id} not found")
            if foundPaymentSupplementFixedData is None:
                raise Exception(f"Payment Supplement Fixed Data with payment supplement id {payment_supplement_id} not found")
            if foundPaymentSupplementDataBanking is None:
                raise Exception(f"Payment Supplement Data Banking with payment supplement id {payment_supplement_id} not found")
            if foundPaymentSupplementTotalTaxes is None:
                raise Exception(f"Payment Supplement Total Taxes with payment supplement id {payment_supplement_id} not found")
            
            json_data["payment_supplement_fixed_data"] = foundPaymentSupplementFixedData.model_dump(mode="json")
            json_data["payment_supplement_data_banking"] = foundPaymentSupplementDataBanking.model_dump(mode="json")
            json_data["payment_supplement"] = foundPaymentSupplement.model_dump(mode="json")
            json_data["payment_supplement_total_taxes"] = foundPaymentSupplementTotalTaxes.model_dump(mode="json")
            
            foundPaymentSupplementComplements = self.session_manager.session.query(
                PaymentSupplementComplement,
            ).filter(PaymentSupplementComplement.payment_supplement_id == payment_supplement_id).all()
            if foundPaymentSupplementComplements is None or len(foundPaymentSupplementComplements) == 0:
                raise Exception(f"Payment Supplement Complements with payment supplement id {payment_supplement_id} not found")
            
            for payment_supplement_complement in foundPaymentSupplementComplements:
                foundPaymentSupplementComplementTaxes = self.session_manager.session.query(
                    PaymentSupplementTaxes
                ).filter(PaymentSupplementTaxes.payment_supplement_tax_id == payment_supplement_complement.payment_supplement_tax_id).one_or_none()
                if foundPaymentSupplementComplementTaxes is None:
                    raise Exception(f"Payment Supplement Complement Taxes with payment supplement tax id {payment_supplement_complement.payment_supplement_tax_id} not found")

                foundPaymentSupplementDoctoRels = self.session_manager.session.query(
                    PaymentSupplementDoctoRel
                ).filter(PaymentSupplementDoctoRel.payment_supplement_complement_id == payment_supplement_complement.payment_supplement_complement_id).all()
                if foundPaymentSupplementDoctoRels is None or len(foundPaymentSupplementDoctoRels) == 0:
                    raise Exception(f"Payment Supplement Docto Rels with payment supplement complement id {payment_supplement_complement.payment_supplement_complement_id} not found")
                
                lastPaymentId = payment_supplement_complement.payment_id
                
                payment_supplement_complement_docto_rels = []
                
                for payment_supplement_docto_rel in foundPaymentSupplementDoctoRels:
                    foundPaymentSupplementDoctoRelTaxes = self.session_manager.session.query(
                        PaymentSupplementTaxes
                    ).filter(PaymentSupplementTaxes.payment_supplement_tax_id == payment_supplement_docto_rel.payment_supplement_tax_id).one_or_none()
                    if foundPaymentSupplementDoctoRelTaxes is None:
                        raise Exception(f"Payment Supplement Docto Rel Taxes with payment supplement tax id {payment_supplement_docto_rel.payment_supplement_tax_id} not found")
                    
                    dict_docto_rel = payment_supplement_docto_rel.model_dump(mode="json")
                    dict_docto_rel["payment_supplement_docto_rel_taxes"] = foundPaymentSupplementDoctoRelTaxes.model_dump(mode="json")
                    payment_supplement_complement_docto_rels.append(dict_docto_rel)
                dict_supplement_complement = payment_supplement_complement.model_dump(mode="json")
                dict_supplement_complement["payment_supplement_complement_taxes"] = foundPaymentSupplementComplementTaxes.model_dump(mode="json")
                dict_supplement_complement["payment_supplement_docto_rels"] = payment_supplement_complement_docto_rels
                json_data["payment_supplement_complements"].append(dict_supplement_complement)
            if len(json_data["payment_supplement_complements"]) == 0:
                raise Exception("No valid payment supplements created")

            foundPaymentSupplement.object_status_id = PaymentSupplementStatus.PENDIENTE_DE_TIMBRAR.value
            foundPaymentSupplement.updated_at = pendulum.now(TZ)
            foundPaymentSupplement.updated_by = email
            seq_repo = SequenceRepository()
            
            new_payment_supplement_group = PaymentSupplementGroup(
                payment_supplement_group_id=uuid7(),
                payment_supplement_id=foundPaymentSupplement.payment_supplement_id,
                group_number=seq_repo.get_nextval(PAYMENT_SUPPLEMENT_GROUP_COUNTER),
                payment_id=lastPaymentId,
                created_at=pendulum.now(TZ),
                created_by=email,
            )

            new_electronic_postmark = ElectronicPostmark(
                electronic_postmark_id=uuid7(),
                cfdi_id=foundPaymentSupplement.payment_supplement_id,
                tracking_folio=self.get_next_tracking_folio_electronic_postmark(),
                cat_document_type_id=CatDocumentTypes.COMPLEMENTO_DE_PAGO.value,
                operation_type="ALTA"
            )

            self.session_manager.session.add(foundPaymentSupplement)
            self.session_manager.session.add(new_payment_supplement_group)
            json_data["payment_supplement_group"] = new_payment_supplement_group.model_dump(mode="json")
            json_data["electronic_postmark"] = new_electronic_postmark.model_dump(mode="json")

            self.session_manager.session.commit()

            formatted_json_data = deep_type_to_string(json_data)
            json_data_final = self.stringify_dict_items(formatted_json_data)

            return json_data_final
        except Exception as e:
            self.logger.error(f"\nError at send_payment_supplement_from_pue_invoice: {str(e)}\n")
            return {"error": str(e)}

    def get_banking_institutions_for_supplement_group(self):
        try:
            allBankingInstitutions = self.session_manager.session.query(
                CatBankingInstitution.cat_banking_institution_id,
                CatBankingInstitution.short_name,
                CatBankingInstitution.name,
                CatBankingInstitution.bank_account,
                CatBankingInstitution.bank_reference,
                CatBankingInstitution.object_status_id,
                CatBankingInstitution.rfc,
                CatBankingInstitution.sap_bank,
                CatBankingInstitution.external_id,
            ).all()
            return allBankingInstitutions
        except Exception as e:
            self.logger.error(f"\nError at get_banking_institutions_for_supplement_group: {str(e)}\n")
            return {"error": str(e)}

    def create_payment_supplement_group_by_customer(self, data, context):
        try:
            payment_recept = PaymentReceiptRepository(None, self.session_manager)
            json_data = {"data": []}

            folios_interfactura = []

            email = context.get("email", None)
            ensure_instance_or_exception(email, "Email not found in context")

            for group in data:
                query_next_group_val = self.session_manager.session.execute(
                    text(f'SELECT last_value FROM {SCHEMA_BILLING}."PAYMENT_SUPPLEMENT_COMPLEMENT_COUNTER";')
                )
                next_val = query_next_group_val.fetchone()[0]

                groupCustomerShortName = group.get("customer_short_name", None)
                ensure_instance_or_exception(groupCustomerShortName, "Customer short name not found in group of data")
                groupPayments = group.get("payments", None)
                ensure_instance_or_exception(groupPayments, f"Payments not found in group with customer short name {groupCustomerShortName}")

                json_data_unit = {
                    "payment_supplement_complements": [],
                    "payment_supplement_total_taxes": None,
                    "payment_supplement_fixed_data": None,
                    "payment_supplement_data_banking": None,
                    "payment_supplement": None,
                    "payment_supplement_group": None,
                    "electronic_postmark": None,
                }

                lastPaymentSupplementIdInGroup = groupPayments[-1].get("payment_supplement_ids", [None])[-1]
                ensure_instance_or_exception(lastPaymentSupplementIdInGroup, "Last payment supplement id not found in last payment of group of data")

                foundLastPaymentSupplementInGroupInstances = self.session_manager.session.query(
                    PaymentSupplement,
                    PaymentSupplementFixedData,
                    PaymentSupplementDataBanking
                ).join(
                    PaymentSupplementFixedData, PaymentSupplementFixedData.payment_supplement_id == PaymentSupplement.payment_supplement_id, isouter=True
                ).join(
                    PaymentSupplementDataBanking, PaymentSupplementDataBanking.payment_supplement_data_banking_id == PaymentSupplement.payment_supplement_data_banking_id, isouter=True
                ).where(
                    PaymentSupplement.payment_supplement_id == lastPaymentSupplementIdInGroup
                ).one_or_none()
                ensure_instance_or_exception(foundLastPaymentSupplementInGroupInstances, f"Payment Supplement instances not found with payment supplement id {lastPaymentSupplementIdInGroup}")

                [
                    foundLastPaymentSupplementInGroup, 
                    foundLastPaymentSupplementFixedDataInGroup, 
                    foundLastPaymentSupplementDataBankingInGroup
                ] = foundLastPaymentSupplementInGroupInstances

                ensure_instance_or_exception(foundLastPaymentSupplementInGroup, f"Payment Supplement with id {lastPaymentSupplementIdInGroup} not found")
                ensure_instance_or_exception(foundLastPaymentSupplementFixedDataInGroup, f"Payment Supplement Fixed Data with payment supplement id {lastPaymentSupplementIdInGroup} not found")
                ensure_instance_or_exception(foundLastPaymentSupplementDataBankingInGroup, f"Payment Supplement Data Banking with payment supplement id {lastPaymentSupplementIdInGroup} not found")

                lastCatBankingInstitutionInGroup = self.session_manager.session.query(
                    CatBankingInstitution.cat_banking_institution_id,
                    CatBankingInstitution.short_name,
                    CatBankingInstitution.name,
                ).where(
                    CatBankingInstitution.cat_banking_institution_id == foundLastPaymentSupplementDataBankingInGroup.cat_banking_institution_id
                ).one_or_none()
                ensure_instance_or_exception(lastCatBankingInstitutionInGroup, f"Cat Banking Institution not found with id {foundLastPaymentSupplementDataBankingInGroup.cat_banking_institution_id}")

                new_payment_supplement = PaymentSupplement(
                    payment_supplement_id=uuid7(),
                    subsidiary_id=foundLastPaymentSupplementInGroup.subsidiary_id,
                    payment_id=foundLastPaymentSupplementInGroup.payment_id,
                    object_status_id=PaymentSupplementStatus.PENDIENTE_DE_TIMBRAR.value,
                    payment_supplement_year=foundLastPaymentSupplementInGroup.payment_supplement_year,
                    payment_operation_number=foundLastPaymentSupplementInGroup.payment_operation_number,
                    payment_amount=Decimal("0"),
                    payment_exchange_rate=foundLastPaymentSupplementInGroup.payment_exchange_rate,
                    payment_currency=foundLastPaymentSupplementInGroup.payment_currency,
                    cat_moneda_sat_id=foundLastPaymentSupplementInGroup.cat_moneda_sat_id,
                    payment_forma_pago=foundLastPaymentSupplementInGroup.payment_forma_pago,
                    cat_formapago_sat_id=foundLastPaymentSupplementInGroup.cat_formapago_sat_id,
                    created_by=email,
                    created_at=pendulum.now(TZ),
                    updated_by=email,
                    updated_at=pendulum.now(TZ)
                )

                new_payment_supplement_total_taxes = PaymentSupplementTotalTaxes(
                    payment_supplement_total_taxes_id=uuid7(),
                    payment_supplement_id=new_payment_supplement.payment_supplement_id,
                    total_base_iva_exento=0,
                    total_impuesto_iva_cero=0,
                    total_base_iva_cero=0,
                    total_impuesto_iva_8=0,
                    total_base_iva_8=0,
                    total_impuesto_iva_16=0,
                    total_base_iva_16=0,
                    total_retenciones_ieps=0,
                    total_retenciones_isr=0,
                    total_retenciones_iva=0,
                    created_by=email,
                    created_at=pendulum.now(TZ),
                    updated_by=email,
                    updated_at=pendulum.now(TZ)
                )

                new_payment_supplement_fixed_data = PaymentSupplementFixedData(
                    payment_supplement_fixed_data_id=uuid7(),
                    payment_supplement_id=new_payment_supplement.payment_supplement_id,
                    company_id=foundLastPaymentSupplementFixedDataInGroup.company_id,
                    customer_id=foundLastPaymentSupplementFixedDataInGroup.customer_id,
                    ri=foundLastPaymentSupplementFixedDataInGroup.ri,
                    company_zip_code=foundLastPaymentSupplementFixedDataInGroup.company_zip_code,
                    regimen_fiscal_emisor=foundLastPaymentSupplementFixedDataInGroup.regimen_fiscal_emisor,
                    rfc_emisor_cuenta_ordenante=foundLastPaymentSupplementFixedDataInGroup.rfc_emisor_cuenta_ordenante,
                    id_direccion_emision=foundLastPaymentSupplementFixedDataInGroup.id_direccion_emision,
                    pago_fecha_pago=foundLastPaymentSupplementFixedDataInGroup.pago_fecha_pago,
                    rfc_receptor=foundLastPaymentSupplementFixedDataInGroup.rfc_receptor,
                    customer_name_id=foundLastPaymentSupplementFixedDataInGroup.customer_name_id,
                    customer_address_id=foundLastPaymentSupplementFixedDataInGroup.customer_address_id,
                    id_externo_receptor=foundLastPaymentSupplementFixedDataInGroup.id_externo_receptor,
                    receptor_short_name=foundLastPaymentSupplementFixedDataInGroup.receptor_short_name,
                    receptor_name=foundLastPaymentSupplementFixedDataInGroup.receptor_name,
                    regimen_fiscal_receptor=foundLastPaymentSupplementFixedDataInGroup.regimen_fiscal_receptor,
                    domicilio_fiscal_receptor=foundLastPaymentSupplementFixedDataInGroup.domicilio_fiscal_receptor,
                    created_by=email,
                    created_at=pendulum.now(TZ),
                    updated_by=email,
                    updated_at=pendulum.now(TZ)
                )

                new_payment_supplement_group = PaymentSupplementGroup(
                    payment_supplement_group_id=uuid7(),
                    payment_supplement_id=new_payment_supplement.payment_supplement_id,
                    group_number=next_val,
                    payment_id=new_payment_supplement.payment_id,
                    created_at=pendulum.now(TZ),
                    created_by=email,
                )

                new_electronic_postmark = ElectronicPostmark(
                    electronic_postmark_id=uuid7(),
                    cfdi_id=new_payment_supplement.payment_supplement_id,
                    tracking_folio=self.get_next_tracking_folio_electronic_postmark(),
                    cat_document_type_id=CatDocumentTypes.COMPLEMENTO_DE_PAGO.value,
                    operation_type="ALTA",
                    created_by=email,
                    created_at=pendulum.now(TZ),
                    updated_by=email,
                    updated_at=pendulum.now(TZ)
                )
                cfdi_relationship = self.add_cfdi_to_payment_complement(group.get("cfdi"),new_payment_supplement.payment_supplement_id, email)
                payment_recept.create_payment_receipt_by_payment(new_payment_supplement.payment_id)
                folios_interfactura.append(new_electronic_postmark.tracking_folio)

                json_data_unit["payment_supplement_data_banking"] = foundLastPaymentSupplementDataBankingInGroup.model_dump(mode="json")
                json_data_unit["payment_supplement_fixed_data"] = new_payment_supplement_fixed_data.model_dump(mode="json")
                dict_payment_supplement = new_payment_supplement.model_dump(mode="json")
                dict_payment_supplement["payment_exchange_rate"] = format_decimal(new_payment_supplement.payment_exchange_rate)
                json_data_unit["payment_supplement"] = dict_payment_supplement
                json_data_unit["payment_supplement_group"] = new_payment_supplement_group.model_dump(mode="json")
                json_data_unit["electronic_postmark"] = new_electronic_postmark.model_dump(mode="json")

                self.session_manager.session.add(new_payment_supplement)
                self.session_manager.session.flush()
                # self.session_manager.session.add(new_payment_supplement_total_taxes)
                self.session_manager.session.add(new_payment_supplement_fixed_data)
                self.session_manager.session.add(new_payment_supplement_group)
                self.session_manager.session.flush()

                new_payment_supplement_complements = []

                for payment in groupPayments:
                    form_data_banking_values = payment.get("data_banking", None)
                    ensure_instance_or_exception(form_data_banking_values, "Data banking not found in payment of group of data")

                    payment_supplement_ids = payment.get("payment_supplement_ids", None)
                    ensure_instance_or_exception(payment_supplement_ids, "Payment supplement ids not found in payment of group of data")

                    banco = form_data_banking_values.get("banco", None)
                    delete_data_banking = form_data_banking_values.get("delete_data_banking", False)

                    foundCatBankingInstitution = CatBankingInstitution()

                    if banco and banco != "empty":
                        foundCatBankingInstitution = self.session_manager.session.query(
                            CatBankingInstitution.cat_banking_institution_id,
                            CatBankingInstitution.short_name,
                            CatBankingInstitution.name,
                            CatBankingInstitution.rfc,
                        ).where(
                            CatBankingInstitution.cat_banking_institution_id == banco,
                        ).one_or_none()

                    for payment_supplement_id in payment_supplement_ids:
                        foundPaymentSupplementInstances = self.session_manager.session.query(
                            PaymentSupplement,
                            PaymentSupplementFixedData,
                        ).join(
                            PaymentSupplementFixedData, PaymentSupplementFixedData.payment_supplement_id == PaymentSupplement.payment_supplement_id, isouter=True
                        ).filter(PaymentSupplement.payment_supplement_id == payment_supplement_id).one_or_none()
                        ensure_instance_or_exception(foundPaymentSupplementInstances, f"Payment Supplement Instances not found with id {payment_supplement_id}")

                        [
                            foundPaymentSupplement,
                            foundPaymentSupplementFixedData
                        ] = foundPaymentSupplementInstances

                        ensure_instance_or_exception(foundPaymentSupplement, f"Payment Supplement with id {payment_supplement_id} not found")

                        foundPaymentSupplement.object_status_id = PaymentSupplementStatus.AGRUPADO.value
                        foundPaymentSupplement.updated_by = email
                        foundPaymentSupplement.updated_at = pendulum.now(TZ)

                        self.session_manager.session.add(foundPaymentSupplement)
                        self.session_manager.session.flush()

                        allRelatedPaymentSupplementComplements = self.session_manager.session.query(
                            PaymentSupplementComplement
                        ).filter(
                            PaymentSupplementComplement.payment_supplement_id == payment_supplement_id
                        ).all()
                        if not allRelatedPaymentSupplementComplements:
                            raise PaymentSupplementError(f"Payment Supplement Complements with payment supplement id {payment_supplement_id} not found")

                        for payment_supplement_complement in allRelatedPaymentSupplementComplements:
                            foundPaymentSupplementComplementTaxes = self.session_manager.session.query(
                                PaymentSupplementTaxes
                            ).filter(
                                PaymentSupplementTaxes.payment_supplement_tax_id == payment_supplement_complement.payment_supplement_tax_id
                            ).one_or_none()
                            ensure_instance_or_exception(foundPaymentSupplementComplementTaxes, f"Payment Supplement Complement Taxes with payment supplement tax id {payment_supplement_complement.payment_supplement_tax_id} not found")

                            allRelatedPaymentSupplementComplementDoctoRels = self.session_manager.session.query(
                                PaymentSupplementDoctoRel
                            ).filter(
                                PaymentSupplementDoctoRel.payment_supplement_complement_id == payment_supplement_complement.payment_supplement_complement_id
                            ).all()
                            if not allRelatedPaymentSupplementComplementDoctoRels:
                                raise PaymentSupplementError(f"Payment Supplement Docto Rels with payment supplement complement id {payment_supplement_complement.payment_supplement_complement_id} not found")
                            
                            new_payment_supplement_complement_data_banking = format_data_banking(form_data_banking_values, foundLastPaymentSupplementDataBankingInGroup, foundCatBankingInstitution, email)

                            foundPaymentSupplementComplementTaxes.payment_supplement_id = new_payment_supplement.payment_supplement_id
                            foundPaymentSupplementComplementTaxes.updated_by = email
                            foundPaymentSupplementComplementTaxes.updated_at = pendulum.now(TZ)

                            payment_supplement_complement.payment_supplement_id = new_payment_supplement.payment_supplement_id
                            payment_supplement_complement.updated_by = email
                            payment_supplement_complement.updated_at = pendulum.now(TZ)

                            dict_payment_supplement_complement = payment_supplement_complement.model_dump(mode="json")
                            dict_payment_supplement_complement["payment_exchange_rate"] = format_decimal(payment_supplement_complement.payment_exchange_rate)
                            dict_payment_supplement_complement["payment_supplement_complement_taxes"] = foundPaymentSupplementComplementTaxes.model_dump(mode="json")
                            dict_payment_supplement_complement["payment_supplement_data_banking"] = new_payment_supplement_complement_data_banking.model_dump(mode="json")
                            dict_payment_supplement_complement["payment_supplement_docto_rels"] = []

                            self.session_manager.session.add(foundPaymentSupplementComplementTaxes)
                            self.session_manager.session.add(payment_supplement_complement)
                            if not delete_data_banking:
                                self.session_manager.session.add(new_payment_supplement_complement_data_banking)

                            for payment_supplement_docto_rel in allRelatedPaymentSupplementComplementDoctoRels:
                                foundPaymentSupplementDoctoRelTaxes = self.session_manager.session.query(
                                    PaymentSupplementTaxes
                                ).filter(
                                    PaymentSupplementTaxes.payment_supplement_tax_id == payment_supplement_docto_rel.payment_supplement_tax_id
                                ).one_or_none()
                                ensure_instance_or_exception(foundPaymentSupplementDoctoRelTaxes, f"Payment Supplement Docto Rel Taxes with payment supplement tax id {payment_supplement_docto_rel.payment_supplement_tax_id} not found")

                                self._add_to_total_taxes(new_payment_supplement_total_taxes, foundPaymentSupplementDoctoRelTaxes.cat_tax_id, foundPaymentSupplementDoctoRelTaxes.base, foundPaymentSupplementDoctoRelTaxes.importe)

                                payment_supplement_docto_rel.payment_supplement_id = new_payment_supplement.payment_supplement_id
                                payment_supplement_docto_rel.updated_by = email
                                payment_supplement_docto_rel.updated_at = pendulum.now(TZ)

                                foundPaymentSupplementDoctoRelTaxes.payment_supplement_id = new_payment_supplement.payment_supplement_id
                                foundPaymentSupplementDoctoRelTaxes.updated_by = email
                                foundPaymentSupplementDoctoRelTaxes.updated_at = pendulum.now(TZ)

                                self.session_manager.session.add(payment_supplement_docto_rel)
                                self.session_manager.session.add(foundPaymentSupplementDoctoRelTaxes)

                                dict_payment_supplement_docto_rel = payment_supplement_docto_rel.model_dump(mode="json")
                                dict_payment_supplement_docto_rel["payment_supplement_docto_rel_taxes"] = foundPaymentSupplementDoctoRelTaxes.model_dump(mode="json")
                                dict_payment_supplement_complement["payment_supplement_docto_rels"].append(dict_payment_supplement_docto_rel)
                            new_payment_supplement_complements.append(dict_payment_supplement_complement)
                json_data_unit["payment_supplement_complements"] = new_payment_supplement_complements
                json_data_unit["payment_supplement_total_taxes"] = format_total_taxes(new_payment_supplement_total_taxes)
                json_data_unit["related_cfdi"] = cfdi_relationship
                json_data["data"].append(json_data_unit)
            formatted_json_data = deep_type_to_string(json_data)
            json_data_final = self.stringify_dict_items(formatted_json_data)
            result_obj = {
                "data": json_data_final,
                "folios_interfactura": folios_interfactura,
            }
            return result_obj
        except Exception as e:
            self.logger.error(f"\nError at create_payment_supplement_group_by_customer: {str(e)}\n")
            return {"error": str(e)}

    def create_payment_supplement_group_by_payment(self, data, context):
        try:
            payment_recept = PaymentReceiptRepository(None, self.session_manager)
            json_data = {"data": []}

            folios_interfactura = []

            email = context.get("email", None)
            ensure_instance_or_exception(email, "Email not found in context")

            for group in data:
                query_next_group_val = self.session_manager.session.execute(
                    text(f'SELECT last_value FROM {SCHEMA_BILLING}."PAYMENT_SUPPLEMENT_COMPLEMENT_COUNTER";')
                )
                next_val = query_next_group_val.fetchone()[0]

                groupCustomerShortName = group.get("customer_short_name", None)
                ensure_instance_or_exception(groupCustomerShortName, "Customer short name not found in group of data")
                payment_supplement_ids = group.get("payment_supplement_ids", None)
                ensure_instance_or_exception(payment_supplement_ids, f"Payment supplement ids not found in group with customer short name {groupCustomerShortName} and sap reference {group.get('sap_reference', 'N/A')}")

                json_data_unit = {
                    "payment_supplement_complements": [],
                    "payment_supplement_total_taxes": None,
                    "payment_supplement_fixed_data": None,
                    "payment_supplement_data_banking": None,
                    "payment_supplement": None,
                    "payment_supplement_group": None,
                    "electronic_postmark": None,
                }

                lastPaymentSupplementIdInGroup = payment_supplement_ids[-1]
                ensure_instance_or_exception(lastPaymentSupplementIdInGroup, "Last payment supplement id not found in last payment of group of data")

                foundLastPaymentSupplementInGroupInstances = self.session_manager.session.query(
                    PaymentSupplement,
                    PaymentSupplementFixedData,
                    PaymentSupplementDataBanking
                ).join(
                    PaymentSupplementFixedData, PaymentSupplementFixedData.payment_supplement_id == PaymentSupplement.payment_supplement_id, isouter=True
                ).join(
                    PaymentSupplementDataBanking, PaymentSupplementDataBanking.payment_supplement_data_banking_id == PaymentSupplement.payment_supplement_data_banking_id, isouter=True
                ).where(
                    PaymentSupplement.payment_supplement_id == lastPaymentSupplementIdInGroup
                ).one_or_none()
                ensure_instance_or_exception(foundLastPaymentSupplementInGroupInstances, f"Payment Supplement instances not found with payment supplement id {lastPaymentSupplementIdInGroup}")

                [
                    foundLastPaymentSupplementInGroup, 
                    foundLastPaymentSupplementFixedDataInGroup, 
                    foundLastPaymentSupplementDataBankingInGroup
                ] = foundLastPaymentSupplementInGroupInstances

                ensure_instance_or_exception(foundLastPaymentSupplementInGroup, f"Payment Supplement with id {lastPaymentSupplementIdInGroup} not found")
                ensure_instance_or_exception(foundLastPaymentSupplementFixedDataInGroup, f"Payment Supplement Fixed Data with payment supplement id {lastPaymentSupplementIdInGroup} not found")
                ensure_instance_or_exception(foundLastPaymentSupplementDataBankingInGroup, f"Payment Supplement Data Banking with payment supplement id {lastPaymentSupplementIdInGroup} not found")

                lastCatBankingInstitutionInGroup = self.session_manager.session.query(
                    CatBankingInstitution.cat_banking_institution_id,
                    CatBankingInstitution.short_name,
                    CatBankingInstitution.name,
                ).where(
                    CatBankingInstitution.cat_banking_institution_id == foundLastPaymentSupplementDataBankingInGroup.cat_banking_institution_id
                ).one_or_none()
                ensure_instance_or_exception(lastCatBankingInstitutionInGroup, f"Cat Banking Institution not found with id {foundLastPaymentSupplementDataBankingInGroup.cat_banking_institution_id}")

                new_payment_supplement = PaymentSupplement(
                    payment_supplement_id=uuid7(),
                    subsidiary_id=foundLastPaymentSupplementInGroup.subsidiary_id,
                    payment_id=foundLastPaymentSupplementInGroup.payment_id,
                    object_status_id=PaymentSupplementStatus.PENDIENTE_DE_TIMBRAR.value,
                    payment_supplement_year=foundLastPaymentSupplementInGroup.payment_supplement_year,
                    payment_operation_number=foundLastPaymentSupplementInGroup.payment_operation_number,
                    payment_amount=Decimal("0"),
                    payment_exchange_rate=foundLastPaymentSupplementInGroup.payment_exchange_rate,
                    payment_currency=foundLastPaymentSupplementInGroup.payment_currency,
                    cat_moneda_sat_id=foundLastPaymentSupplementInGroup.cat_moneda_sat_id,
                    payment_forma_pago=foundLastPaymentSupplementInGroup.payment_forma_pago,
                    cat_formapago_sat_id=foundLastPaymentSupplementInGroup.cat_formapago_sat_id,
                    created_by=email,
                    created_at=pendulum.now(TZ),
                    updated_by=email,
                    updated_at=pendulum.now(TZ)
                )

                new_payment_supplement_total_taxes = PaymentSupplementTotalTaxes(
                    payment_supplement_total_taxes_id=uuid7(),
                    payment_supplement_id=new_payment_supplement.payment_supplement_id,
                    total_base_iva_exento=0,
                    total_impuesto_iva_cero=0,
                    total_base_iva_cero=0,
                    total_impuesto_iva_8=0,
                    total_base_iva_8=0,
                    total_impuesto_iva_16=0,
                    total_base_iva_16=0,
                    total_retenciones_ieps=0,
                    total_retenciones_isr=0,
                    total_retenciones_iva=0,
                    created_by=email,
                    created_at=pendulum.now(TZ),
                    updated_by=email,
                    updated_at=pendulum.now(TZ)
                )

                new_payment_supplement_fixed_data = PaymentSupplementFixedData(
                    payment_supplement_fixed_data_id=uuid7(),
                    payment_supplement_id=new_payment_supplement.payment_supplement_id,
                    company_id=foundLastPaymentSupplementFixedDataInGroup.company_id,
                    customer_id=foundLastPaymentSupplementFixedDataInGroup.customer_id,
                    ri=foundLastPaymentSupplementFixedDataInGroup.ri,
                    company_zip_code=foundLastPaymentSupplementFixedDataInGroup.company_zip_code,
                    regimen_fiscal_emisor=foundLastPaymentSupplementFixedDataInGroup.regimen_fiscal_emisor,
                    rfc_emisor_cuenta_ordenante=foundLastPaymentSupplementFixedDataInGroup.rfc_emisor_cuenta_ordenante,
                    id_direccion_emision=foundLastPaymentSupplementFixedDataInGroup.id_direccion_emision,
                    pago_fecha_pago=foundLastPaymentSupplementFixedDataInGroup.pago_fecha_pago,
                    rfc_receptor=foundLastPaymentSupplementFixedDataInGroup.rfc_receptor,
                    customer_name_id=foundLastPaymentSupplementFixedDataInGroup.customer_name_id,
                    customer_address_id=foundLastPaymentSupplementFixedDataInGroup.customer_address_id,
                    id_externo_receptor=foundLastPaymentSupplementFixedDataInGroup.id_externo_receptor,
                    receptor_short_name=foundLastPaymentSupplementFixedDataInGroup.receptor_short_name,
                    receptor_name=foundLastPaymentSupplementFixedDataInGroup.receptor_name,
                    regimen_fiscal_receptor=foundLastPaymentSupplementFixedDataInGroup.regimen_fiscal_receptor,
                    domicilio_fiscal_receptor=foundLastPaymentSupplementFixedDataInGroup.domicilio_fiscal_receptor,
                    created_by=email,
                    created_at=pendulum.now(TZ),
                    updated_by=email,
                    updated_at=pendulum.now(TZ)
                )

                new_payment_supplement_group = PaymentSupplementGroup(
                    payment_supplement_group_id=uuid7(),
                    payment_supplement_id=new_payment_supplement.payment_supplement_id,
                    group_number=next_val,
                    payment_id=new_payment_supplement.payment_id,
                    created_at=pendulum.now(TZ),
                    created_by=email,
                )

                new_electronic_postmark = ElectronicPostmark(
                    electronic_postmark_id=uuid7(),
                    cfdi_id=new_payment_supplement.payment_supplement_id,
                    tracking_folio=self.get_next_tracking_folio_electronic_postmark(),
                    cat_document_type_id=CatDocumentTypes.COMPLEMENTO_DE_PAGO.value,
                    operation_type="ALTA",
                    created_by=email,
                    created_at=pendulum.now(TZ),
                    updated_by=email,
                    updated_at=pendulum.now(TZ)
                )

                cfdi_relationship = self.add_cfdi_to_payment_complement(group.get("cfdi"),new_payment_supplement.payment_supplement_id, email)
                payment_recept.create_payment_receipt_by_payment(new_payment_supplement.payment_id)
                folios_interfactura.append(new_electronic_postmark.tracking_folio)

                json_data_unit["payment_supplement_data_banking"] = foundLastPaymentSupplementDataBankingInGroup.model_dump(mode="json")
                json_data_unit["payment_supplement_fixed_data"] = new_payment_supplement_fixed_data.model_dump(mode="json")
                dict_payment_supplement = new_payment_supplement.model_dump(mode="json")
                dict_payment_supplement["payment_exchange_rate"] = format_decimal(new_payment_supplement.payment_exchange_rate)
                json_data_unit["payment_supplement"] = dict_payment_supplement
                json_data_unit["payment_supplement_group"] = new_payment_supplement_group.model_dump(mode="json")
                json_data_unit["electronic_postmark"] = new_electronic_postmark.model_dump(mode="json")

                self.session_manager.session.add(new_payment_supplement)
                self.session_manager.session.flush()
                # self.session_manager.session.add(new_payment_supplement_total_taxes)
                self.session_manager.session.add(new_payment_supplement_fixed_data)
                self.session_manager.session.add(new_payment_supplement_group)
                self.session_manager.session.flush()

                new_payment_supplement_complements = []

                form_data_banking_values = group.get("data_banking", None)
                ensure_instance_or_exception(form_data_banking_values, "Data banking not found in payment of group of data")

                banco = form_data_banking_values.get("banco", None)
                delete_data_banking = form_data_banking_values.get("delete_data_banking", False)

                foundCatBankingInstitution = CatBankingInstitution()

                if banco and banco != "empty":
                    foundCatBankingInstitution = self.session_manager.session.query(
                        CatBankingInstitution.cat_banking_institution_id,
                        CatBankingInstitution.short_name,
                        CatBankingInstitution.name,
                        CatBankingInstitution.rfc,
                    ).where(
                        CatBankingInstitution.cat_banking_institution_id == banco,
                    ).one_or_none()

                for payment_supplement_id in payment_supplement_ids:
                    foundPaymentSupplementInstances = self.session_manager.session.query(
                        PaymentSupplement,
                        PaymentSupplementFixedData,
                    ).join(
                        PaymentSupplementFixedData, PaymentSupplementFixedData.payment_supplement_id == PaymentSupplement.payment_supplement_id, isouter=True
                    ).filter(PaymentSupplement.payment_supplement_id == payment_supplement_id).one_or_none()
                    ensure_instance_or_exception(foundPaymentSupplementInstances, f"Payment Supplement Instances not found with id {payment_supplement_id}")

                    [
                        foundPaymentSupplement,
                        foundPaymentSupplementFixedData
                    ] = foundPaymentSupplementInstances

                    ensure_instance_or_exception(foundPaymentSupplement, f"Payment Supplement with id {payment_supplement_id} not found")

                    foundPaymentSupplement.object_status_id = PaymentSupplementStatus.AGRUPADO.value
                    foundPaymentSupplement.updated_by = email
                    foundPaymentSupplement.updated_at = pendulum.now(TZ)

                    self.session_manager.session.add(foundPaymentSupplement)
                    self.session_manager.session.flush()

                    allRelatedPaymentSupplementComplements = self.session_manager.session.query(
                        PaymentSupplementComplement
                    ).filter(
                        PaymentSupplementComplement.payment_supplement_id == payment_supplement_id
                    ).all()
                    if not allRelatedPaymentSupplementComplements:
                        raise PaymentSupplementError(f"Payment Supplement Complements with payment supplement id {payment_supplement_id} not found")

                    for payment_supplement_complement in allRelatedPaymentSupplementComplements:
                        foundPaymentSupplementComplementTaxes = self.session_manager.session.query(
                            PaymentSupplementTaxes
                        ).filter(
                            PaymentSupplementTaxes.payment_supplement_tax_id == payment_supplement_complement.payment_supplement_tax_id
                        ).one_or_none()
                        ensure_instance_or_exception(foundPaymentSupplementComplementTaxes, f"Payment Supplement Complement Taxes with payment supplement tax id {payment_supplement_complement.payment_supplement_tax_id} not found")

                        allRelatedPaymentSupplementComplementDoctoRels = self.session_manager.session.query(
                            PaymentSupplementDoctoRel
                        ).filter(
                            PaymentSupplementDoctoRel.payment_supplement_complement_id == payment_supplement_complement.payment_supplement_complement_id
                        ).all()
                        if not allRelatedPaymentSupplementComplementDoctoRels:
                            raise PaymentSupplementError(f"Payment Supplement Docto Rels with payment supplement complement id {payment_supplement_complement.payment_supplement_complement_id} not found")
                            
                        new_payment_supplement_complement_data_banking = format_data_banking(form_data_banking_values, foundLastPaymentSupplementDataBankingInGroup, foundCatBankingInstitution, email)

                        foundPaymentSupplementComplementTaxes.payment_supplement_id = new_payment_supplement.payment_supplement_id
                        foundPaymentSupplementComplementTaxes.updated_by = email
                        foundPaymentSupplementComplementTaxes.updated_at = pendulum.now(TZ)

                        payment_supplement_complement.payment_supplement_id = new_payment_supplement.payment_supplement_id
                        payment_supplement_complement.updated_by = email
                        payment_supplement_complement.updated_at = pendulum.now(TZ)

                        dict_payment_supplement_complement = payment_supplement_complement.model_dump(mode="json")
                        dict_payment_supplement_complement["payment_exchange_rate"] = format_decimal(payment_supplement_complement.payment_exchange_rate)
                        dict_payment_supplement_complement["payment_supplement_complement_taxes"] = foundPaymentSupplementComplementTaxes.model_dump(mode="json")
                        dict_payment_supplement_complement["payment_supplement_data_banking"] = new_payment_supplement_complement_data_banking.model_dump(mode="json")
                        dict_payment_supplement_complement["payment_supplement_docto_rels"] = []

                        self.session_manager.session.add(foundPaymentSupplementComplementTaxes)
                        self.session_manager.session.add(payment_supplement_complement)
                        if not delete_data_banking:
                            self.session_manager.session.add(new_payment_supplement_complement_data_banking)

                        for payment_supplement_docto_rel in allRelatedPaymentSupplementComplementDoctoRels:
                            foundPaymentSupplementDoctoRelTaxes = self.session_manager.session.query(
                                PaymentSupplementTaxes
                            ).filter(
                                PaymentSupplementTaxes.payment_supplement_tax_id == payment_supplement_docto_rel.payment_supplement_tax_id
                            ).one_or_none()
                            ensure_instance_or_exception(foundPaymentSupplementDoctoRelTaxes, f"Payment Supplement Docto Rel Taxes with payment supplement tax id {payment_supplement_docto_rel.payment_supplement_tax_id} not found")

                            self._add_to_total_taxes(new_payment_supplement_total_taxes, foundPaymentSupplementDoctoRelTaxes.cat_tax_id, foundPaymentSupplementDoctoRelTaxes.base, foundPaymentSupplementDoctoRelTaxes.importe)

                            payment_supplement_docto_rel.payment_supplement_id = new_payment_supplement.payment_supplement_id
                            payment_supplement_docto_rel.updated_by = email
                            payment_supplement_docto_rel.updated_at = pendulum.now(TZ)

                            foundPaymentSupplementDoctoRelTaxes.payment_supplement_id = new_payment_supplement.payment_supplement_id
                            foundPaymentSupplementDoctoRelTaxes.updated_by = email
                            foundPaymentSupplementDoctoRelTaxes.updated_at = pendulum.now(TZ)

                            self.session_manager.session.add(payment_supplement_docto_rel)
                            self.session_manager.session.add(foundPaymentSupplementDoctoRelTaxes)

                            dict_payment_supplement_docto_rel = payment_supplement_docto_rel.model_dump(mode="json")
                            dict_payment_supplement_docto_rel["payment_supplement_docto_rel_taxes"] = foundPaymentSupplementDoctoRelTaxes.model_dump(mode="json")
                            dict_payment_supplement_complement["payment_supplement_docto_rels"].append(dict_payment_supplement_docto_rel)
                        new_payment_supplement_complements.append(dict_payment_supplement_complement)
                json_data_unit["payment_supplement_complements"] = new_payment_supplement_complements
                json_data_unit["payment_supplement_total_taxes"] = format_total_taxes(new_payment_supplement_total_taxes)
                json_data_unit["related_cfdi"] = cfdi_relationship
                json_data_unit["payment_supplement_total_taxes"] = format_total_taxes(new_payment_supplement_total_taxes)
                json_data["data"].append(json_data_unit)
            formatted_json_data = deep_type_to_string(json_data)
            json_data_final = self.stringify_dict_items(formatted_json_data)
            result_obj = {
                "data": json_data_final,
                "folios_interfactura": folios_interfactura,
            }
            return result_obj
        except Exception as e:
            self.logger.error(f"\nError at create_payment_supplement_group_by_payment: {str(e)}\n")
            return {"error": str(e)}
    
    def add_cfdi_to_payment_complement(self, cfdi_ids, payment_supplement_id, email):
        if not cfdi_ids:
            return
        
        for entity_id in cfdi_ids:
            self.update_status(entity_id, payment_supplement_id, email)
        
        query = select(ElectronicPostmark.uuid_postmark)\
            .where(ElectronicPostmark.cfdi_id.in_(cfdi_ids), 
                ElectronicPostmark.operation_type=="ALTA")
        
        uuids_postmark = self.session_manager.session.exec(query).all()
        
        return [str(item) for item in uuids_postmark]
    
    def update_status(self, entity_id, payment_supplement_id, email):
        cfdi = CfdisRelationship(
            cfdi_relationship_id=uuid7(),
            document_id=payment_supplement_id,
            related_document_id=entity_id,
            cat_document_type_id=CatDocumentTypes.COMPLEMENTO_DE_PAGO.value,
            date=pendulum.now(tz=TZ),
            cat_tiporelacion_sat_id=CatTipoRelacionSat.REPLACE_CFDI_04.value,
            object_status_id= Generico.ACTIVO.value,
            created_by=email
            )
        self.session_manager.session.add(cfdi)
            
        query = select(PaymentSupplement).where(
            PaymentSupplement.payment_supplement_id == entity_id
            )
            
        payment_supplement = self.session_manager.session.exec(query).one_or_none()
        payment_supplement.object_status_id = PaymentSupplementStatus.ENV_CANCELACION.value

    def update_change_status(self, payment_complement_id: str, status: str):
        session = self.session_manager.session
        try:
            payment_supplement_complement = session.exec(
                select(PaymentSupplementComplement).where(
                    PaymentSupplementComplement.payment_supplement_id == payment_complement_id
                )
            ).one_or_none()

            if not payment_supplement_complement:
                raise ValueError("No se encontró el complemento de pago especificado.")

            payment_supplement = session.exec(
                select(PaymentSupplement).where(
                    PaymentSupplement.payment_supplement_id == payment_supplement_complement.payment_supplement_id
                )
            ).one_or_none()

            if not payment_supplement:
                raise ValueError(f"No se encontró el complemento de pago especificado.")

            docto_rel_list = session.exec(
                select(PaymentSupplementDoctoRel).where(
                    PaymentSupplementDoctoRel.payment_supplement_id == payment_supplement_complement.payment_supplement_id
                )
            ).all()

            if not docto_rel_list:
                raise ValueError(f"No se encontraron registros para el complemento")

            for docto_rel in docto_rel_list:
                payment_invoice_list = session.exec(
                    select(PaymentInvoice).where(
                        (PaymentInvoice.invoice_id == docto_rel.invoice_id) &
                        (PaymentInvoice.payment_id == payment_supplement.payment_id)
                    )
                ).all()

                if not payment_invoice_list:
                    raise ValueError(f"No se encontraron facturas relacionadas")
                else:
                    if status == "TIMBRADO":
                        if str(payment_supplement.object_status_id) != PaymentSupplementStatus.TIMBRADO.value:
                            raise ValueError(f"El complemento no está en estado 'TIMBRADO' y no puede cambiarse.")
                        payment_supplement.object_status_id = PaymentSupplementStatus.POR_SUSTITUIR.value

                    elif status == "POR SUSTITUIR":
                        if str(payment_supplement.object_status_id) != PaymentSupplementStatus.POR_SUSTITUIR.value:
                            raise ValueError(f"El complemento no está en estado 'POR SUSTITUIR' y no puede cambiarse.")
                        payment_supplement.object_status_id = PaymentSupplementStatus.TIMBRADO.value

                    else:
                        raise ValueError(f"Estatus '{status}' no reconocido. Usa 'TIMBRADO' o 'POR SUSTITUIR'.")
                
                for invoice in payment_invoice_list:
                    receipts = session.exec(
                        select(PaymentReceipt).where(
                            PaymentReceipt.invoice_id == invoice.invoice_id
                        )
                    ).all()

                    if not receipts:
                        raise ValueError(f"No se encontró ningún registro")

                    for receipt in receipts:
                        if status == "TIMBRADO":
                            receipt.is_available = True
                        elif status == "POR SUSTITUIR":
                            receipt.is_available = False
                        session.add(receipt)

            session.add(payment_supplement)
            session.refresh(payment_supplement)

            return {
                "payment_supplement_id": str(payment_supplement.payment_supplement_id),
                "new_status": str(payment_supplement.object_status_id),
                "message": "Estatus actualizado correctamente."
            }

        except Exception as e:
            response = str(e)
            json.dumps(response)
            return response 
