from decimal import Decimal
import logging
import pendulum
from result import Err, Ok
from datetime import datetime
from sqlmodel import and_, select, func, String, literal, extract, case, MetaData
from sqlalchemy.orm import aliased, selectinload
from domain.entities.customers.customer_address import CustomerAddress
from sqlalchemy import Table, MetaData, case, cast, String, extract, literal, update
from domain.entities.addendas.addendas import RegistersAddendasDetails, RegistersAddendasHeaders
from domain.entities.customers.shared_customers import SharedCustomers
from domain.entities.catalogs.business_areas import BusinessAreas
from domain.entities.catalogs.cat_formapago_sat import CatFormaPagoSat
from domain.entities.catalogs.cat_invoice_operation_class import (
    CatInvoiceOperationClass,
)
from domain.entities.catalogs.cat_invoice_subcategories import CatInvoiceSubTypes
from domain.entities.catalogs.cat_invoicing_types import CatInvoicingTypes
from domain.entities.catalogs.cat_metodopago_sat import CatMetodoPagoSat
from domain.entities.catalogs.cat_sansa_airplanes import CatSansaAirplanes
from domain.entities.catalogs.cat_sansa_destinities import CatSansaDestinities
from domain.entities.catalogs.cat_sansa_passengers import CatSansaPassengers
from domain.entities.catalogs.cat_sansa_rates import CatSansaRates
from domain.entities.catalogs.cat_sansa_tripulations import CatSansaTripulations
from domain.entities.customers.customer_names import CustomerNames
from domain.entities.invoice.flight_plan import FlightPlan
from domain.utils.responses import PaginationTest
from domain.utils.rounder import to_decimal_with_two_places
from infrastructure.session_manager import SessionManager

from ..base_repository import BaseRepository
from domain.entities.filter import FilterBilling, FilterBillingCreditNotes
from domain.entities.models import PaymentInvoice
from domain.entities.credit.credit import CreditNote
from domain.entities.companies.company import Company
from domain.utils.constants import TZ, CatTipoRelacionSat
from domain.entities.invoice.invoices import Invoices
from domain.utils.response_message import ErrorMessage
from domain.entities.catalogs.cat_taxes import CatTaxes
from domain.entities.companies.subsidiary import Subsidiaries
from domain.entities.contracts.contracts import Contract
from domain.entities.catalogs.cat_series import CatSeries
from domain.entities.customers.customers import Customers
from domain.entities.invoice.invoice_classification import InvoiceClassification
from domain.entities.catalogs.cat_status import CatStatus
from domain.strategies.invoice_strategy import InvoiceStrategy
from domain.repositories.credit.credit import CreditNoteInvoice
from domain.repositories.invoice.invoice_repository import InvoiceBalanceRepository
from domain.entities.catalogs.object_status import ObjectStatus
from domain.entities.catalogs.cat_moneda_sat import CatMonedaSat
from domain.entities.invoice.invoice_details import InvoiceDetails
from domain.entities.invoice.invoice_fix_data import InvoiceFixData
from domain.entities.invoice.billing_policy_setup import PolicySetup
from domain.utils.query_builder import QueryBuilder, apply_strategies
from domain.entities.contracts.contracts_invoice import ContractsInvoice
from domain.utils.status_enums import Facturas, Generico, NotasDeCredito, StatusClient
from domain.entities.invoice.electronic_postmark import ElectronicPostmark
from domain.entities.catalogs.cat_conversion_type import cat_conversion_type
from domain.entities.catalogs.cat_claveunidad_sat import CatClaveunidadSat
from domain.entities.catalogs.cat_productos_servicios_sat import (
    CatProductosServiciosSat,
)
from domain.entities.invoice.invoice_classification import InvoiceClassification
from domain.entities.catalogs.cat_payment_invoice import CatPaymentInvoice
from domain.entities.catalogs.cat_usocfdi_sat import CatUsocfdiSat
from domain.entities.catalogs.cat_regimenfiscal_sat import CatRegimenfiscalSat
from domain.entities.catalogs.cat_taxes import CatTaxes
from domain.entities.catalogs.cat_regimenfiscal_sat import CatRegimenfiscalSat
from domain.entities.invoice.invoice_cuenta_terceros import InvoiceCuentaTerceros
from domain.entities.catalogs.cat_metodopago_sat import CatMetodoPagoSat
from domain.entities.promissory_note.invoice_promissory_note import (
    InvoicePromissoryNote,
)
from domain.entities.credit.credit import CfdisRelationship, CreditNoteFixedData
from domain.entities.filter import (
    FilterInvoiceForCFDIRelationship,
    FilterPolicyByClassification,
)
from domain.entities.filter import FilterInvoicesByCompanyClientYear
from typing import List

from domain.entities.catalogs.cat_invoicing_types import CatInvoicingTypes
from domain.entities.catalogs.cat_invoice_subcategories import CatInvoiceSubTypes
from domain.entities.catalogs.cat_invoice_operation_class import CatInvoiceOperationClass
from domain.entities.catalogs.cat_payment_invoice import CatPaymentInvoice
from domain.entities.invoice.invoices import Invoices
from domain.entities.invoice.invoice_request import InvoiceRequest
from domain.entities.customers.shared_customers import SharedCustomers
from domain.entities.invoice.receivable_classes import ReceivableClasses
from domain.entities.catalogs.cat_documents_type import GeneralDocument

logger = logging.getLogger(__name__)

class  ClassificationRepository(BaseRepository):
    def __init__(self, model, session) -> None:
        super().__init__(model, session)
        self.metadata = MetaData()
        self.session_manager = session

    def get_invoices_for_classification(self, filters: FilterBilling):

        invoices_status = [
            Facturas.PENDIENTE_DE_PAGO.value,
            Facturas.PAGADA_PARCIALMENTE.value
            ]

        cus_obj_est = aliased(ObjectStatus)
        inv_obj_est = aliased(ObjectStatus)
        CustomerState = aliased(CatStatus)
        InvoiceState = aliased(CatStatus)

        credit_notes_cte = (
            select(
                CreditNoteInvoice.invoice_id,
                func.coalesce(func.sum(CreditNoteInvoice.subtotal_related), 0).label("credit_note_related")
            )
            .group_by(CreditNoteInvoice.invoice_id)
            .cte("credit_notes_cte")
        )

        payments_cte = (
            select(
                PaymentInvoice.invoice_id,
                func.round(
                    func.sum(
                        case(
                            (cat_conversion_type.operation == '*', 
                                (PaymentInvoice.amount_related + PaymentInvoice.financial_expense) * PaymentInvoice.exchange_rate),
                            (cat_conversion_type.operation == '/',
                                (PaymentInvoice.amount_related + PaymentInvoice.financial_expense) / PaymentInvoice.exchange_rate),
                            else_=(PaymentInvoice.amount_related + PaymentInvoice.financial_expense)
                        )
                    ), 2
                ).label("adjusted_payment")
            )
            .join(cat_conversion_type, cat_conversion_type.cat_conversion_type_id == PaymentInvoice.cat_conversion_type_id, isouter=True)
            .group_by(PaymentInvoice.invoice_id)
            .cte("payments_cte")
        )

        query = (
            select(
                Subsidiaries.name.label("subsidiary"),
                Customers.short_name.label("clv_customer"),
                Customers.name.label("customer"),
                CustomerState.name.label("customer_status"),
                Invoices.serial_number.label("serie"),
                Invoices.invoice_id.label("document_id"),
                Invoices.folio,
                CatMonedaSat.name.label("currency"),
                Invoices.total.label("amount"),
                Invoices.days_antiquity,
                Invoices.date_invoice.label("document_date"),
                Invoices.date_maturity,
                Invoices.object_status_id.label("doc_status_id"),
                InvoiceState.name.label("doc_status"),
                CustomerNames.name,
                ReceivableClasses.receivable_class_id,
                ReceivableClasses.name.label("receivable_class"),
                func.round(
                    Invoices.subtotal - (func.coalesce(payments_cte.c.adjusted_payment, 0) + func.coalesce(credit_notes_cte.c.credit_note_related, 0)), 2
                ).label("balance")
            )
            .select_from(SharedCustomers)
            .join(
                Customers, Customers.customer_id == SharedCustomers.customer_id
            )
            .join(
                Subsidiaries, 
                Subsidiaries.subsidiary_id == SharedCustomers.subsidiary_id
            )
            .join(
                cus_obj_est,
                cus_obj_est.object_status_id == SharedCustomers.object_status_id
            )
            .join(CustomerState, cus_obj_est.cat_status_id == CustomerState.cat_status_id)
            .join(Invoices, and_(
                SharedCustomers.customer_id == Invoices.customer_id,
                SharedCustomers.subsidiary_id == Invoices.subsidiary_id
            ))
            .join(
                CatMonedaSat, 
                Invoices.cat_moneda_sat_id == CatMonedaSat.cat_moneda_sat_id
            )
            .join(
                inv_obj_est,
                inv_obj_est.object_status_id == Invoices.object_status_id
            )
            .join(
                InvoiceState,
                inv_obj_est.cat_status_id == InvoiceState.cat_status_id
            )
            .join(
                ReceivableClasses,
                Invoices.receivable_class_id == ReceivableClasses.receivable_class_id
            )
            .join(
                InvoiceFixData,
                Invoices.invoice_id == InvoiceFixData.invoice_id, isouter=True
            )
            .join(
                CustomerNames,
                CustomerNames.customer_name_id == InvoiceFixData.customer_name_id,
                isouter=True
            )
            .outerjoin(payments_cte, payments_cte.c.invoice_id == Invoices.invoice_id)
            .outerjoin(credit_notes_cte, credit_notes_cte.c.invoice_id == Invoices.invoice_id)
            .distinct() 
        )

        if filters.object_status_ids:
            query = query.where(Invoices.object_status_id.in_(filters.object_status_ids))
        else:
            query = query.where(Invoices.object_status_id.in_(invoices_status))
        if filters.cat_invoices_types_ids:
            query = query.where(cus_obj_est.object_status_id.in_([StatusClient.ACTIVO.value, StatusClient.CARTERA_VENCIDA.value]))
            query = query.where(Invoices.receivable_class_id.in_(filters.cat_invoices_types_ids))
        else:
            if filters.amount_end:
                initial = filters.amount_init if filters.amount_init else 0
                query = query.where(
                    func.round(
                        Invoices.subtotal - (
                            func.coalesce(payments_cte.c.adjusted_payment, 0) + 
                            func.coalesce(credit_notes_cte.c.credit_note_related, 0)
                        ), 2
                    ).between(initial, filters.amount_end)
                )
            else:
                query = query.where(
                    func.round(
                        Invoices.subtotal - (
                            func.coalesce(payments_cte.c.adjusted_payment, 0) + 
                            func.coalesce(credit_notes_cte.c.credit_note_related, 0)
                        ), 2
                    ) > 0
                )
        if filters.subsidiary_id:
            query = query.where(SharedCustomers.subsidiary_id == filters.subsidiary_id)
        if filters.customer_ids:
            customer_ids = filters.customer_ids

            id_list = customer_ids.split(',')

            query = query.where(SharedCustomers.customer_id.in_(id_list))
        if filters.date_init:
            date_init = datetime.strptime(filters.date_init, "%d/%m/%Y").date()            
            if filters.date_end:
                date_end = datetime.strptime(filters.date_end, "%d/%m/%Y").date()
                query = query.where(func.date(Invoices.date_invoice).between(date_init, date_end))
            else:
                query = query.where(func.date(Invoices.date_invoice) >= date_init)
        if filters.folio_invoice_init:
            query = query.filter(
                cast(Invoices.folio, String).like(f'%{filters.folio_invoice_init}%')
            )
        if filters.status:
            if int(filters.status):
                query = query.where(SharedCustomers.object_status_id == StatusClient.CARTERA_VENCIDA.value)

        subquery = query.subquery()

        count_query = (
            select( subquery.c.doc_status.label("status"), 
                func.count().label("count")
            )
        )

        if filters.cat_invoices_types_ids:
            if len(filters.cat_invoices_types_ids) == 1:
                count_query = (
                    select( 
                        subquery.c.doc_status.label("status"), 
                        func.count().label("count")
                    )
                    .where(subquery.c.doc_status_id.in_(invoices_status))
                    .group_by(subquery.c.doc_status)
                )
            else:
                count_query = (
                    select( 
                        subquery.c.receivable_class.label("status"), 
                        func.count().label("count")
                    )
                    .where(
                        subquery.c.receivable_class_id.in_(filters.cat_invoices_types_ids)
                    )
                    .group_by(subquery.c.receivable_class)
                )
        elif filters.object_status_ids:
            count_query = (
                select(
                    subquery.c.doc_status.label("status"), func.count().label("count")
                )
                .where(subquery.c.doc_status_id.in_(filters.object_status_ids))
                .group_by(subquery.c.doc_status)
            )
        
        results = self.session_manager.session.exec(count_query).all()
        
        if filters.name and filters.name != "0":
            if len(filters.cat_invoices_types_ids) == 1:
                query = query.where(Invoices.object_status_id == invoices_status[int(filters.name)-1])
            else:
                query = query.where(Invoices.receivable_class_id == filters.cat_invoices_types_ids[int(filters.name)-1])

        pagination = PaginationTest(
            session=self.session.session,
            query=query,
            page=int(filters.page),
            per_page=int(filters.max_rows),
        )

        invoices = []
        for item in pagination.items:
            invoice_dict = item._asdict()
            invoices.append(invoice_dict)

        return {
            "total_records": pagination.total_records,
            "page": pagination.page,
            "per_page": pagination.per_page,
            "total_pages": pagination.total_pages,
            "next_page": pagination.next_page,
            "prev_page": pagination.prev_page,
            "has_next": pagination.has_next,
            "has_prev": pagination.has_prev,
            "data": invoices,
            "count": results,
            "all_records": pagination.total_records,
        }
    
    def update_invoice_field(self, updateData: GeneralDocument, field: str = "object_status_id"): 
        now = pendulum.now("America/Mexico_City")

        query = (
            update(Invoices)
            .where(Invoices.invoice_id.in_(updateData.document_ids))
            .values({field: updateData.object_status_id, "updated_at": now})
        )

        result = self.session_manager.session.execute(query)
        self.session_manager.session.commit()

        return result.rowcount if result.rowcount > 0 else 0