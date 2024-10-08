import logging
import pendulum
from result import Err
from sqlalchemy import Table, MetaData, distinct, text
from sqlalchemy.orm import aliased
from sqlmodel import Session, select, func, extract
from ..base_repository import BaseRepository
from domain.entities.contracts.contracts import Contract
# from domain.entities.invoice.invoice_fix_data import InvoiceFixData

from domain.entities.filter import (
    FilterContractsByCompanyClientYear
)


class FilteredContractRepository(BaseRepository):
    def __init__(self, model, session) -> None:
        super().__init__(model, session)
        self.metadata = MetaData()
        self.session_manager = session

    def filtered_contracts_by_company_client_year(self, filter: FilterContractsByCompanyClientYear):

        
        stmt = select(Contract).where(True)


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
