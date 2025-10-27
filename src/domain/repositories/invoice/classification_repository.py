import logging
import pendulum
from ..base_repository import BaseRepository
from datetime import datetime
from sqlmodel import and_, select, func, String,MetaData
from sqlalchemy.orm import aliased
from sqlalchemy import MetaData, cast, String, update, delete
from domain.entities.customers.shared_customers import SharedCustomers
from domain.entities.customers.customer_names import CustomerNames
from domain.entities.filter import FilterBilling
from domain.entities.invoice.invoices import Invoices
from domain.entities.credit.credit import (
    CfdisRelationship,
    CreditNote,
    CreditNoteFixedData,
    CreditNoteDetail,
    CreditNoteInvoice,
)
from domain.entities.companies.subsidiary import Subsidiaries
from domain.entities.customers.customers import Customers
from domain.entities.catalogs.cat_status import CatStatus
from domain.entities.catalogs.object_status import ObjectStatus
from domain.entities.catalogs.cat_moneda_sat import CatMonedaSat
from domain.entities.invoice.invoice_fix_data import InvoiceFixData
from domain.entities.invoice.invoices import Invoices
from domain.entities.customers.shared_customers import SharedCustomers
from domain.entities.invoice.receivable_classes import ReceivableClasses
from domain.entities.catalogs.cat_documents_type import GeneralDocument
from domain.utils.responses import PaginationTest
from domain.utils.status_enums import Facturas, StatusClient, receivableReserva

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
                Invoices.balance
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
                        Invoices.balance, 2
                    ).between(initial, filters.amount_end)
                )
            else:
                query = query.where(
                    func.round(
                        Invoices.balance, 2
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
    
    def update_invoice_field(self, updateData: GeneralDocument, field: str = "object_status_id", email=""): 
        now = pendulum.now("America/Mexico_City")

        query = (
            update(Invoices)
            .where(Invoices.invoice_id.in_(updateData.document_ids))
            .values({field: updateData.object_status_id, "updated_at": now, "updated_by": email})
        )

        result = self.session_manager.session.execute(query)
        self.session_manager.session.commit()

        return result.rowcount if result.rowcount > 0 else 0
    
    def delete_doc_cancellation(self, document_id):
        session = self.session_manager.session
        reserva = (
            receivableReserva.AUDITORIA_RESERVA.value,
            receivableReserva.INCOBRABLE_RESERVA.value,
            receivableReserva.JURIDICO_RESERVA.value,
            receivableReserva.PCJ_RESERVA.value
        )

        stmt = select(
            CreditNoteInvoice.credit_note_id,
            CreditNoteInvoice.invoice_id,
            CreditNoteInvoice.total_related
        ).where(
            and_(
                CreditNoteInvoice.document_id == document_id,
                CreditNoteInvoice.receivable_class_id.in_(reserva)
            )
        )

        row = session.execute(stmt).first()
        
        if not row:
            return 
    
        credit_note_id, invoice_id, total = row

        try:
            session.execute(delete(CreditNoteInvoice).where(CreditNoteInvoice.credit_note_id == credit_note_id))
            session.execute(delete(CreditNoteDetail).where(CreditNoteDetail.credit_note_id == credit_note_id))
            session.execute(delete(CreditNoteFixedData).where(CreditNoteFixedData.credit_note_id == credit_note_id))

            parent = session.get(CreditNote, credit_note_id)
            if parent:
                session.delete(parent)

                if invoice_id and total:
                    stmt = (
                        update(Invoices)
                        .where(Invoices.invoice_id == invoice_id)
                        .values(balance=total)
                    )

                    session.execute(stmt)
                session.commit()
        except Exception as e:
            session.rollback()
            logger.error(f"Error deleting cancellation document: {e}")
            raise
