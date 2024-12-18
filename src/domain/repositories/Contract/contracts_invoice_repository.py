import logging
import pendulum
from result import Err
from sqlalchemy import Table, MetaData, distinct, text, or_, update, and_
from sqlalchemy.orm import aliased
from sqlmodel import Session, select, func, extract
from uuid_extensions import uuid7
from ..base_repository import BaseRepository
from domain.utils.constants import ErrorCode
from domain.entities.contracts.contracts_invoice import ContractsInvoice

from domain.repositories.Contract.contract import ContractRepository
from domain.entities.invoice.invoices import Invoices
from domain.entities.customers.customers import Customers
from domain.entities.customers.customers_integration import CustomersIntegration
from application.actions.invoice.invoice import validate_balance_contract
from domain.entities.invoice.invoice_fix_data import InvoiceFixData
from typing import List
import pendulum
from domain.utils.constants import TZ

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
    

    def delete_and_reinsert_invoices(
        self, invoice_ids: List[str], contract_origin: str, contract_destiny: str,
            clientSelected: str, clientDestination: str, accountSelected: str, accountDestination: str
    ):
        rfc_origin = (
        self.session_manager.session
        .query(InvoiceFixData.rfc)
        .filter(InvoiceFixData.invoice_id.in_(invoice_ids))
        .distinct()
        .scalar()
        )
        rfc_origin = rfc_origin.replace("-", "")
        if accountDestination:
            destination_field = CustomersIntegration.customer_integration_id
            destination_value = accountDestination
            destination_table = CustomersIntegration.rfc
        if clientDestination:
            destination_field = Customers.customer_id
            destination_value = clientDestination
            destination_table = Customers.rfc     
        else:
            destination_field = Customers.customer_id
            destination_value = clientSelected
            destination_table = Customers.rfc

        rfc_destination = (
            self.session_manager.session
            .query(destination_table)
            .filter(destination_field == destination_value)
            .distinct()
            .scalar()
        )

        rfc_destination = rfc_destination.replace("-", "")

        if rfc_origin != rfc_destination:
            self.session_manager.session.rollback()
            return None
        is_origin_contract = contract_origin != 'sin_contrato'
        try:
        
            invoices_to_move = self.session_manager.session.query(Invoices).filter(
                Invoices.invoice_id.in_(invoice_ids)
            ).all()

            if not invoices_to_move:
                return
        
            contract_repository = ContractRepository(self.session_manager)

            for invoice in invoices_to_move:
                amount_to_bill = invoice.subtotal if not is_origin_contract else invoice.subtotal
                invoice_id = invoice.invoice_id
                available_to_bill, failed_contract_name = validate_balance_contract(
                    contract_destiny, amount_to_bill, self.session_manager
                )

                if not available_to_bill:
                    raise Exception(f"{ErrorCode.CONTRACT_BALANCE_ERROR.value}{failed_contract_name}")
                else:
                    contract_repository.update_invoiced_amount_balance_contract(
                        contract_destiny, amount_to_bill
                    )
            
                if is_origin_contract:
                    contract_repository.update_invoiced_amount_balance_contract(
                        contract_origin, -amount_to_bill
                    )
                if clientDestination is None and accountDestination is None:
                    stmt1 = (
                        update(Invoices)
                        .where(Invoices.invoice_id == invoice_id)
                        .where(Invoices.customer_id == clientSelected)
                        .values(
                            customer_id = clientSelected,
                            updated_at = pendulum.now(tz=TZ),
                                )
                    )
                    self.session_manager.session.exec(stmt1)
                    self.session_manager.session.commit()


                if clientDestination is not None and accountDestination is None:

                    stmt2 = (
                        update(Invoices)
                        .where(Invoices.invoice_id == invoice_id)
                        .where(Invoices.customer_id == clientSelected)
                        .values(customer_id  = clientDestination,
                            updated_at = pendulum.now(tz=TZ),
                                )
                    )
                    self.session_manager.session.exec(stmt2)
                    self.session_manager.session.commit()


                if clientDestination is not None and accountDestination is not None:
                    stmt3 = (
                        update(Invoices)
                        .where(Invoices.invoice_id == invoice_id)
                        .where(Invoices.customer_id == clientSelected)
                        .values(customer_id  = clientDestination,
                            updated_at = pendulum.now(tz=TZ),
                                )
                    )
                    self.session_manager.session.exec(stmt3)
                    self.session_manager.session.commit()

                if contract_origin is not None and clientDestination is None:
                    
                    existing_record = self.session_manager.session.query(self.model).filter(
                    self.model.invoice_id == invoice.invoice_id,
                    self.model.contract_id == contract_destiny
                ).first()
                
                if not existing_record:
                    prev_invoice_data = {
                        'invoice_id': invoice.invoice_id,
                        'contract_invoice_id': uuid7(),
                        'total_amount': invoice.total,
                        'subtotal_amount': invoice.subtotal,
                        'object_status_id': invoice.object_status_id,
                        'percentage': float(invoice.percentage) if hasattr(invoice, 'percentage') and invoice.percentage is not None else 0.0,
                    }
                    new_contract_invoice = self.model(
                        contract_id=contract_destiny,
                        **prev_invoice_data
                    )
                    self.session_manager.session.add(new_contract_invoice)

                else:

                    if contract_origin and contract_origin != "sin_contrato":
                        self.session_manager.session.query(self.model).filter(
                            self.model.invoice_id == invoice.invoice_id,
                            self.model.contract_id == contract_origin
                        ).delete()

                    existing_record = self.session_manager.session.query(self.model).filter(
                        self.model.invoice_id == invoice.invoice_id,
                        self.model.contract_id == contract_destiny
                    ).first()

                    if not existing_record:
                        prev_invoice_data = {
                            'invoice_id': invoice.invoice_id,
                            'contract_invoice_id': uuid7(),
                            'total_amount': invoice.total,
                            'subtotal_amount': invoice.subtotal,
                            'object_status_id': invoice.object_status_id,
                            'percentage': float(invoice.percentage) if hasattr(invoice, 'percentage') and invoice.percentage is not None else 0.0,
                        }
                        new_contract_invoice = self.model(
                            contract_id=contract_destiny,
                            **prev_invoice_data
                        )
                        self.session_manager.session.add(new_contract_invoice)

            # self.session_manager.session.commit()

            invoice_fixed_data_records = self.session_manager.session.query(InvoiceFixData).filter(
                InvoiceFixData.invoice_id.in_(invoice_ids)
            ).all()

            if not invoice_fixed_data_records:
                return

            for invoice_fixed_data in invoice_fixed_data_records:
             
            

                invoice_fixed_data_id = invoice_fixed_data.invoice_fixed_data_id

                account = accountSelected if accountSelected and clientDestination is None else None

                new_customer_integration_id = accountDestination if accountDestination else account

                customer = clientDestination if clientDestination else clientSelected

                stmt4 = (
                    update(InvoiceFixData)
                    .where(InvoiceFixData.invoice_fixed_data_id == invoice_fixed_data_id)    
                    .values(
                        customer_integration_id=new_customer_integration_id,
                        customer_id=customer,
                        updated_at=pendulum.now(tz=TZ)
                    )
                )
                self.session_manager.session.exec(stmt4)
            self.session_manager.session.commit()

            return True
        except Exception as e:
            self.session_manager.session.rollback()
            raise e
