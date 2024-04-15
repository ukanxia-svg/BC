from domain.entities.credit.credit import (
    CfdisRelationship,
    CreditNote,
    CreditNoteDetail,
    CreditNoteFixedData,
    CreditNoteInvoice,
)
from domain.entities.filter import FilterCreditNotes, FilterBilling
from domain.entities.invoice.invoices import Invoices
from domain.entities.credit.credit import CreditNoteFixedData, CreditNoteInvoice
from sqlmodel import select
from sqlalchemy import MetaData, Table
from datetime import datetime
from domain.utils.constants import SCHEMA_BILLING

class CreditNoteRepository:
    def create_table(self, tableName):
        return Table(
            tableName,
            self.metadata,
            autoload_with=self.session_manager.session.bind,
            schema=SCHEMA_BILLING,
        )

    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager
        self.metadata = MetaData()

    def credit_note_add(self, creditNote: CreditNote):
        self.session_manager.session.add(creditNote)

    def credit_note_search(self, filter: FilterCreditNotes, isAFilteredSearch):
        Customers = self.create_table("customers")
        Companies = self.create_table("companies")
        ObjectStatus = self.create_table("object_status")
        CatStatus = self.create_table("cat_status")
        query = select(
                CreditNote.number,
                CreditNote.credit_note_date,
                CatStatus.c.name,
                CreditNote.company_id,
                Companies.c.name,
                Companies.c.short_name,
                CreditNoteFixedData.name,
                CreditNoteFixedData.short_name,
                Invoices.folio
            ).join(
                Companies, Companies.c.company_id == CreditNote.company_id, isouter=True
            ).join(
                CreditNoteFixedData, CreditNote.credit_note_id == CreditNoteFixedData.credit_note_id, isouter=True
            ).join(
                CreditNoteInvoice, CreditNote.credit_note_id == CreditNoteInvoice.credit_note_id, isouter=True
            ).join(
                Invoices, CreditNoteInvoice.invoice_id == Invoices.invoice_id, isouter=True
            ).join(
                ObjectStatus, CreditNote.object_status_id == ObjectStatus.c.object_status_id, isouter=True
            ).join(
                CatStatus, ObjectStatus.c.cat_status_id == CatStatus.c.cat_status_id, isouter=True
            )
        
        if(isAFilteredSearch):
            if filter.company_id:
                query = query.where(CreditNote.company_id == filter.company_id)
            if filter.credit_note_folio_start:
                query = query.where(CreditNote.number >= filter.credit_note_folio_start)
            if filter.credit_note_folio_end:
                query = query.where(CreditNote.number <= filter.credit_note_folio_end)
            if filter.date_init:
                date = datetime.strptime(filter.date_init, "%d/%m/%Y").date()
                query = query.where(CreditNote.credit_note_date >= date)
            if filter.date_end:
                date = datetime.strptime(filter.date_end, "%d/%m/%Y").date()
                query = query.where(CreditNote.credit_note_date <= date)
            if filter.customer_ids != None:
                query = query.where(Customers.c.customer_id.in_(filter.customer_ids.split(",")))
            if filter.client_names != None:
                query = query.where(Customers.c.name.in_(filter.client_names.split(",")))
            if filter.client_short_names != None:
                query = query.where(Customers.c.short_name.in_(filter.client_short_names.split(",")))
            if filter.status != None:
                ObjectStatus = self.create_table("object_status")
                CatStatus = self.create_table("cat_status")

                query = select(CreditNote, CatStatus.c.name)
                query.join(
                    ObjectStatus,
                    CreditNote.object_status_id == ObjectStatus.c.object_status_id,
                ).join(
                    CatStatus,
                    CatStatus.c.cat_status_id == ObjectStatus.c.cat_status_id,
                ).where(filter.status == ObjectStatus.c.object_status_id)
            if filter.subtotal_start != None:
                query = query.where(CreditNote.subtotal >= filter.subtotal_start)
            if filter.subtotal_end != None:
                query = query.where(CreditNote.subtotal <= filter.subtotal_end)
            if filter.tax != None:
                query = query.where(CreditNote.tax_amount == filter.tax)
            if filter.total != None:
                query = query.where(CreditNote.total == filter.total)
            if filter.currency != None:
                Currency = self.create_table("cat_moneda_sat")

                query = select(CreditNote, Currency.c.c_moneda)
                query = query.join(
                    Currency, CreditNote.moneda_sat_id == Currency.c.cat_moneda_sat_id
                ).where(filter.currency == Currency.c.cat_moneda_sat_id)

        return self.session_manager.session.exec(query).all()
    
    def credit_note_cfdi_search(self, filter: FilterBilling, isAFilteredSearch):
        CatRegimenFiscalSat = self.create_table("cat_regimenfiscal_sat")

        query = select(
            CreditNote.number,
            CreditNote.credit_note_date,
            Invoices.folio,
            CatRegimenFiscalSat.c.description
        ).join(
            CreditNoteInvoice, CreditNote.credit_note_id == CreditNoteInvoice.credit_note_id, isouter=True
        ).join(
            CreditNoteFixedData, CreditNote.credit_note_id == CreditNoteFixedData.credit_note_id, isouter= True
        ).join(
            CatRegimenFiscalSat, CreditNoteFixedData.cat_regimenfiscal_sat_id == CatRegimenFiscalSat.c.cat_regimenfiscal_sat_id, isouter= True
        ).join(
            Invoices, Invoices.invoice_id == CreditNoteInvoice.invoice_id, isouter=True
        )

        if isAFilteredSearch:
            if filter.company_id:
                query = query.where(CreditNote.company_id == filter.company_id)
            if filter.subsidiary_id:
                query = query.where(CreditNote.subsidiary_id == filter.subsidiary_id)
            if filter.customer_id:
                query = query.where(CreditNote.customer_id == filter.customer_id)
            if filter.date_init:
                date = datetime.strptime(filter.date_init, "%d/%m/%Y").date()
                query = query.where(CreditNote.credit_note_date >= date)
            if filter.date_end:
                date = datetime.strptime(filter.date_end, "%d/%m/%Y").date()
                query = query.where(CreditNote.credit_note_date <= date)

        return self.session_manager.session.exec(query).all()
    
    def add_relationship(self, data: CfdisRelationship):
        self.session_manager.session.add(data)
        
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
