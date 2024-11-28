import logging
from venv import logger
import pendulum
from result import Err
from sqlalchemy import Table, MetaData, distinct, text, or_
from sqlalchemy.orm import aliased
from sqlmodel import Session, select, func, extract
from uuid_extensions import uuid7

from domain.entities.invoice.contract_invoice import ContractInvoice
from domain.utils.response_message import ErrorMessage
from infrastructure.session_manager import SessionManager
from ..base_repository import BaseRepository
from domain.utils.constants import ErrorCode
from domain.entities.contracts.contracts_invoice import ContractsInvoice
from domain.repositories.Contract.contract import ContractRepository
from domain.entities.invoice.invoices import Invoices
from application.actions.invoice.invoice import validate_balance_contract
# from domain.entities.invoice.invoice_fix_data import InvoiceFixData
from typing import List

from domain.entities.filter import (
    FilterContractsInvoiceByInvoiceId
)


class ContractsInvoiceRepository(BaseRepository):
    def __init__(self, model, session) -> None:
        super().__init__(model, session)
        self.metadata = MetaData()
        self.session_manager = session

    def get_contracts_invoices(self, filter: FilterContractsInvoiceByInvoiceId):

        stmt = select(ContractsInvoice).where(True)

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

    def delete_and_reinsert_invoices(self, invoice_ids: List[str], contract_origin: str, contract_destiny: str):
        if contract_origin == 'sin_contrato':
            contract_origin = None
            invoices_to_move = self.session_manager.session.query(Invoices).filter(
                Invoices.invoice_id.in_(invoice_ids)
            ).all()
        else:
            invoices_to_move = self.session_manager.session.query(self.model).filter(
                self.model.invoice_id.in_(invoice_ids),
                self.model.contract_id == contract_origin
            ).all()
        if not invoices_to_move:
            return

        contract_repository = ContractRepository(self.session_manager)

        for invoice in invoices_to_move:
            if contract_origin is None:
                amount_to_bill = invoice.subtotal  
            else:
                amount_to_bill = invoice.subtotal_amount  

            available_to_bill, failed_contract_name = validate_balance_contract(
                contract_destiny, amount_to_bill, self.session_manager
            )

            if not available_to_bill:
                raise Exception(
                    f"{ErrorCode.CONTRACT_BALANCE_ERROR.value} {failed_contract_name}"
                )
            else:
                contract_repository.update_invoiced_amount_balance_contract(
                    contract_destiny, amount_to_bill
                )

            if contract_origin:
                contract_repository.update_invoiced_amount_balance_contract(
                    contract_origin, -amount_to_bill
                )
                self.session_manager.session.delete(invoice)
            else:
                pass

            if contract_origin is None:
                prev_invoice_data = {
                    'invoice_id': invoice.invoice_id,
                    'total_amount': invoice.total,
                    'subtotal_amount': invoice.subtotal,
                    'object_status_id': invoice.object_status_id,
                    'contract_invoice_id': uuid7(),
                    'percentage': None
                }
            else:
                prev_invoice_data = {
                    'invoice_id': invoice.invoice_id,
                    'percentage': invoice.percentage if invoice.percentage is not None else 0, 
                    'total_amount': invoice.total_amount,
                    'subtotal_amount': invoice.subtotal_amount,
                    'object_status_id': invoice.object_status_id,
                    'contract_invoice_id': uuid7()
                }


            new_contract_invoice = self.model(
                contract_id=contract_destiny,
                **prev_invoice_data
            )
            self.session_manager.session.add(new_contract_invoice)
            self.session_manager.session.commit()
