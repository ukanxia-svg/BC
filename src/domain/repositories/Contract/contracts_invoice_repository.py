import logging
import pendulum
from result import Err
from sqlalchemy import Table, MetaData, distinct, text
from sqlalchemy.orm import aliased
from sqlmodel import Session, select, func, extract
from ..base_repository import BaseRepository
from domain.entities.contracts.contracts_invoice import ContractsInvoice
# from domain.entities.invoice.invoice_fix_data import InvoiceFixData

from domain.entities.filter import (
    FilterContractsInvoiceByInvoiceId
)


class ContractsInvoiceRepository(BaseRepository):
    def __init__(self, model, session) -> None:
        super().__init__(model, session)
        self.metadata = MetaData()
        self.session_manager = session

    def get_contracts_invoices(self, filter: FilterContractsInvoiceByInvoiceId):
        # if not (filter.company_id and filter.customer_id ):
        #    return []
        
        stmt = select(ContractsInvoice).where(True)
    
        # if filter.subsidiary_id:  
        #      stmt = stmt.where(Contract.subsidiary_id == filter.subsidiary_id)
        # if filter.company_id:
        #      stmt = stmt.where(Contract.company_id == filter.company_id)
        # if filter.customer_id:
        #      stmt = stmt.where(Contract.customer_id == filter.customer_id)
        # if filter.contract_id:
        #      stmt = stmt.where(Contract.contract_id == filter.contract_id)
        # if filter.year:
        #     stmt = stmt.where(extract('year', Contract.created_at) == filter.year)

        results = self.session_manager.session.exec(stmt).all()

        formatted_results = [
            {
                "contract_id": result.contract_id,
                "customer_id": result.customer_id,
                "company_id": result.company_id,
                "subsidiary_id": result.subsidiary_id,
                "year": result.year,
                "short_name": result.short_name
            }
            for result in results
        ]    
        return formatted_results

        # stmt2 = select(InvoiceFixData).where(True)
        # updated_data = self.session_manager.session.exec(stmt2).all()

        # invoice_fix_data_dict = {fix_data.invoice_id: fix_data.formatted_folio for fix_data in updated_data}

        # formatted_results = [
        #     {
        #         "invoice_id": result.invoice_id,
        #         "folio": invoice_fix_data_dict[result.invoice_id], 
        #         "customer_id": result.customer_id,
        #         "company_id": result.company_id,
        #         "subsidiary_id": result.subsidiary_id,
        #         "date_invoice": result.date_invoice
        #     }
        #     for result in results
        # ]
        # return formatted_results
