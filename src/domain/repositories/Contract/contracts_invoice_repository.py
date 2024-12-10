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

        print('DATA:', invoice_ids, clientSelected, clientDestination, accountSelected, accountDestination, '\n')

        origin_id = accountSelected if accountSelected else clientSelected

        destination_id = accountDestination if accountDestination else clientDestination

        rfc_origin_q = self.session_manager.session.query(InvoiceFixData.rfc).filter(
            InvoiceFixData.customer_id == origin_id,
            InvoiceFixData.invoice_id.in_(invoice_ids)
        ).distinct()

        rfc_destination_q = self.session_manager.session.query(InvoiceFixData.rfc).filter(
            InvoiceFixData.customer_id == destination_id
        ).distinct()
    

        rfc_origin = rfc_origin_q.all()
        rfc_destination = rfc_destination_q.all()
        
        print('RFCS', rfc_origin, '=', rfc_destination)


        if rfc_origin != rfc_destination:
            print('NO MATCHING RFC')
            raise ValueError("Origin and destination RFC do not match.")
        
        is_origin_contract = contract_origin != 'sin_contrato'
        try:
        
            

            invoices_to_move = self.session_manager.session.query(Invoices).filter(
                Invoices.invoice_id.in_(invoice_ids)
            ).all()

            if not invoices_to_move:
                print("No invoices found to move.")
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
                    stmt = (
                        update(Invoices)
                        .where(Invoices.invoice_id == invoice_id)
                        .where(Invoices.customer_id == clientSelected)
                        .values(customer_id  = clientDestination,
                                updated_at = pendulum.now(tz=TZ),
                                updated_by = 'octavio')
                    )
                    self.session_manager.session.exec(stmt)

                    self.session_manager.session.query(self.model).filter(
                        self.model.invoice_id == invoice.invoice_id,
                        self.model.contract_id == contract_origin
                    ).delete()

                prev_invoice_data = {
                    'invoice_id' : invoice.invoice_id,
                    'contract_invoice_id': uuid7(),
                    'total_amount': invoice.total,
                    'subtotal_amount': invoice.subtotal,
                    'object_status_id': invoice.object_status_id,
                    'percentage': float(invoice.percentage) if hasattr(invoice, 'percentage') and invoice.percentage is not None else 0.0,
                    'updated_by': 'octavio'
                }

                new_contract_invoice = self.model(
                    contract_id=contract_destiny,
                    **prev_invoice_data
                )
                self.session_manager.session.add(new_contract_invoice)
            print("Committing changes to ContractsInvoice...")
            self.session_manager.session.commit()
            print("Changes finished...")

        except Exception as e:
            print(f"Error during ContractsInvoice update: {e}")
            self.session_manager.session.rollback()
            return

        # INVOICE FIXED DATA
        try:
            invoice_fixed_data_records = self.session_manager.session.query(InvoiceFixData).filter(
                InvoiceFixData.invoice_id.in_(invoice_ids)
            ).all()

            if not invoice_fixed_data_records:
                print("No InvoiceFixData records found for the given invoices.")
                return
            


            print(f"Fetched {len(invoice_fixed_data_records)} InvoiceFixData records,", invoice_fixed_data_records)

            for invoice_fixed_data in invoice_fixed_data_records:
                print(f"Processing InvoiceFixData: {invoice_fixed_data.invoice_id}")



                if invoice_fixed_data.customer_id == clientSelected:
                    print(invoice_fixed_data.customer_id,'Invoice_fixed_data customer_id matches    clientSelected', clientSelected)
                    invoice_fixed_data.customer_id = clientDestination
                    print(f"Updated customer_id to {clientDestination} for InvoiceFixData {invoice_fixed_data.invoice_id}")

                if hasattr(invoice_fixed_data, 'customer_integration_id'):
                    print(invoice_fixed_data.customer_integration_id, 'Invoice_fixed_data customer_integration_id matches accountSelected.', accountSelected)
                    invoice_fixed_data_id = invoice_fixed_data.invoice_fixed_data_id
                    print('Here!, invoice_fixed_data_id', invoice_fixed_data_id)
    
    # Determine the value to update customer_integration_id with
                    new_customer_integration_id = accountDestination if accountDestination else accountSelected
    
                    if invoice_fixed_data.customer_integration_id != new_customer_integration_id:
                        print('Starting update final step')
                        invoice_fixed_data.customer_integration_id = new_customer_integration_id
        
                        stmt = (
                            update(InvoiceFixData)
                            .where(InvoiceFixData.invoice_fixed_data_id == invoice_fixed_data_id)
                            .values(
                                customer_integration_id=new_customer_integration_id,
                                customer_id=clientDestination,
                                updated_by='octavio',
                                updated_at=pendulum.now(tz=TZ)
                            )
                        )
                        print('Statement', stmt)
                        self.session_manager.session.exec(stmt)
                        self.session_manager.session.flush()

                        print(f"Updated customer_integration_id to {new_customer_integration_id or 'None'} for InvoiceFixData {invoice_fixed_data.invoice_id}")
                    # invoice_fixed_data.customer_integration_id.update(accountDestination)


        except Exception as e:
            print(f"Error during InvoiceFixData update: {e}")
            self.session_manager.session.rollback()
                    
