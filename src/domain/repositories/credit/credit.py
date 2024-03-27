from domain.entities.credit.credit import (
    CreditNote,
    CreditNoteDetail,
    CreditNoteFixedData,
    CreditNoteInvoice,
)
from domain.entities.filter import FilterCreditNotes
from sqlmodel import select
from sqlalchemy import MetaData, Table
from datetime import datetime


class CreditNoteRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager
        self.metadata = MetaData()

    def credit_note_add(self, creditNote: CreditNote):
        self.session_manager.session.add(creditNote)

    def credit_note_search(self, filter: FilterCreditNotes):
        Customers = Table(
            "customers",
            self.metadata,
            autoload_with=self.session_manager.session.bind,
            schema="billing-collect",
        )

        query = select(CreditNote)

        if filter.credit_note_folio:
            query = query.where(CreditNote.number == filter.credit_note_folio)
        if filter.date:
            date = datetime.strptime(filter.date, "%d/%m/%Y").date()
            query = query.where(CreditNote.credit_note_date == date)
        if filter.customer_ids != None:
            query = query.join(
                Customers, CreditNote.customer_id == Customers.c.customer_id
            ).where(Customers.c.customer_id.in_(filter.customer_ids.split(",")))
        if filter.client_names != None:
            query = query.join(
                Customers, CreditNote.customer_id == Customers.c.customer_id
            ).where(Customers.c.name.in_(filter.client_names.split(",")))
        if filter.client_short_names != None:
            query = query.join(
                Customers, CreditNote.customer_id == Customers.c.customer_id
            ).where(Customers.c.short_name.in_(filter.client_short_names.split(",")))
        if filter.status != None:
            ObjectStatus = Table(
                "object_status",
                self.metadata,
                autoload_with=self.session_manager.session.bind,
                schema="billing-collect",
            )
            CatStatus = Table(
                "cat_status",
                self.metadata,
                autoload_with=self.session_manager.session.bind,
                schema="billing-collect",
            )
            query = select(CreditNote, CatStatus.c.name)
            query = (
                query.join(
                    ObjectStatus,
                    CreditNote.object_status_id == ObjectStatus.c.object_status_id,
                )
                .join(
                    CatStatus,
                    CatStatus.c.cat_status_id == ObjectStatus.c.cat_status_id,
                )
                .where(filter.status == ObjectStatus.c.object_status_id)
            )
        if filter.subtotal != None:
            query = query.where(CreditNote.subtotal == filter.subtotal)
        if filter.tax != None:
            query = query.where(CreditNote.tax_amount == filter.tax)
        if filter.total != None:
            query = query.where(CreditNote.total == filter.total)
        if filter.currency != None:
            Currency = Table(
                "cat_moneda_sat",
                self.metadata,
                autoload_with=self.session_manager.session.bind,
                schema="billing-collect",
            )
            query = select(CreditNote, Currency.c.c_moneda)
            query = query.join(
                Currency, CreditNote.moneda_sat_id == Currency.c.cat_moneda_sat_id
            ).where(filter.currency == Currency.c.cat_moneda_sat_id)

        return self.session_manager.session.exec(query).all()


class CreditNoteDetailRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def credit_note_detail_add(self, creditNoteDetail: CreditNoteDetail):
        self.session_manager.session.add(creditNoteDetail)


class CreditNoteFixedDataRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def credit_note_fixed_data_add(self, creditNoteFixedData: CreditNoteFixedData):
        self.session_manager.session.add(creditNoteFixedData)


class CreditNoteInvoiceRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def add_credit_note_invoince(self, creditNoteInvoice: CreditNoteInvoice):
        self.session_manager.session.add(creditNoteInvoice)
