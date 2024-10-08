import logging
import pendulum
from result import Err
from sqlalchemy import Table, MetaData, distinct, text
from sqlalchemy.orm import aliased
from sqlmodel import Session, select, func, extract
from ..base_repository import BaseRepository
from domain.entities.invoice.invoices import Invoices
from domain.entities.invoice.invoice_fix_data import InvoiceFixData

from domain.entities.filter import (
    FilterInvoicesByCompanyClientYear
)


class FilteredInvoiceRepository(BaseRepository):
    def __init__(self, model, session) -> None:
        super().__init__(model, session)
        self.metadata = MetaData()
        self.session_manager = session

    def filtered_invoices_by_company_client_year(self, filter: FilterInvoicesByCompanyClientYear):
        if not (filter.company_id and filter.customer_id and filter.year):
           return []
        
        stmt = select(Invoices).where(True)
    
        if filter.subsidiary_id:
            stmt = stmt.where(Invoices.subsidiary_id == filter.subsidiary_id)
        if filter.company_id:
            stmt = stmt.where(Invoices.company_id == filter.company_id)
        if filter.customer_id:
            stmt = stmt.where(Invoices.customer_id == filter.customer_id)
        if filter.invoice_id:
            stmt = stmt.where(Invoices.invoice_id == filter.invoice_id)
        if filter.year:
            stmt = stmt.where(extract('year', Invoices.date_invoice) == filter.year)

        results = self.session_manager.session.exec(stmt).all()

        stmt2 = select(InvoiceFixData).where(True)
        updated_data = self.session_manager.session.exec(stmt2).all()

        invoice_fix_data_dict = {fix_data.invoice_id: fix_data.formatted_folio for fix_data in updated_data}

        formatted_results = [
            {
                "invoice_id": result.invoice_id,
                "folio": invoice_fix_data_dict[result.invoice_id], 
                "customer_id": result.customer_id,
                "company_id": result.company_id,
                "subsidiary_id": result.subsidiary_id,
                "date_invoice": result.date_invoice,
                "cost_center": result.cost_center
            }
            for result in results
        ]
        return formatted_results
