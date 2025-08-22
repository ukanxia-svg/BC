import logging
import pendulum
from result import Err
from sqlalchemy import Table, MetaData, distinct, text, or_, update, and_, insert
from sqlalchemy.orm import aliased
from sqlmodel import Session, select, func, extract
from uuid_extensions import uuid7
from ..base_repository import BaseRepository
from domain.utils.constants import ErrorCode
from domain.utils.status_enums import StatusCustomerNames
from domain.entities.contracts.contracts_invoice import ContractsInvoice

from domain.repositories.Contract.contract import ContractRepository
from domain.entities.invoice.invoices import Invoices
from domain.entities.customers.customers import Customers
from domain.entities.customers.customer_names import CustomerNames
from domain.entities.customers.customer_names_integration import CustomerNamesIntegration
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
        try:
            rfc_origin = self._get_and_validate_rfc_origin(invoice_ids)
            if not rfc_origin:
                return None
                
            rfc_destination = self._get_rfc_destination(
                rfc_origin, clientSelected, clientDestination, accountSelected, accountDestination
            )
            
            if not self._validate_rfc_match(rfc_origin, rfc_destination):
                return None
                
            invoices_to_move = self._get_invoices_to_move(invoice_ids)
            if not invoices_to_move:
                return
                
            is_origin_contract = self._is_origin_contract_valid(contract_origin)
            
            self._process_invoices_transfer(
                invoices_to_move, contract_origin, contract_destiny, 
                clientSelected, clientDestination, accountSelected, accountDestination,
                is_origin_contract
            )
            
            self._update_invoice_fixed_data(
                invoice_ids, clientSelected, clientDestination, accountSelected, accountDestination
            )
            
            self.session_manager.session.commit()
            return True
            
        except Exception as e:
            self.session_manager.session.rollback()
            raise e
    
    def _get_and_validate_rfc_origin(self, invoice_ids: List[str]):
        rfc_origin = (
            self.session_manager.session
            .query(func.replace(InvoiceFixData.rfc, "-", ""))
            .filter(InvoiceFixData.invoice_id.in_(invoice_ids))
            .distinct()
            .all()
        )
        
        rfc_origin = [rfc[0] for rfc in rfc_origin]
        
        if len(rfc_origin) > 1:
            raise ValueError("Los RFC de las facturas seleccionadas no coinciden")
        
        return rfc_origin[0].replace("-", "") if rfc_origin and rfc_origin[0] else None
    
    def _get_rfc_destination(self, rfc_origin, clientSelected, clientDestination, accountSelected, accountDestination):
        destination_config = self._get_destination_configuration(
            clientSelected, clientDestination, accountSelected, accountDestination
        )
        
        rfc_destination = (
            self.session_manager.session
            .query(destination_config['destination_table'])
            .filter(
                and_(
                    destination_config['destination_field'] == destination_config['destination_value'],
                    func.replace(destination_config['rfc_field'], "-", "") == rfc_origin,
                    destination_config['status'] == StatusCustomerNames.ACTIVO.value
                )
            )
            .limit(1)
            .scalar()
        )
        
        return rfc_destination.replace("-", "") if rfc_destination else None
    
    def _get_destination_configuration(self, clientSelected, clientDestination, accountSelected, accountDestination):
        if self._should_use_integration_config(accountDestination):
            return {
                'destination_value': accountDestination,
                'destination_field': CustomerNamesIntegration.customer_integration_id,
                'destination_table': CustomerNamesIntegration.rfc,
                'status': CustomerNamesIntegration.object_status_id,
                'rfc_field': CustomerNamesIntegration.rfc
            }
        else:
            destination_value = clientDestination or (clientSelected or None)
            destination_value = accountDestination or destination_value
            return {
                'destination_value': destination_value,
                'destination_field': CustomerNames.customer_id,
                'destination_table': CustomerNames.rfc,
                'status': CustomerNames.object_status_id,
                'rfc_field': CustomerNames.rfc
            }
    
    def _should_use_integration_config(self, accountDestination):
        # ! Don't remove False "fallback"
        return accountDestination and False
        
    
    def _validate_rfc_match(self, rfc_origin, rfc_destination):
        if rfc_origin != rfc_destination:
            self.session_manager.session.rollback()
            return False
        return True
    
    def _get_invoices_to_move(self, invoice_ids: List[str]):
        return self.session_manager.session.query(Invoices).filter(
            Invoices.invoice_id.in_(invoice_ids)
        ).all()
    
    def _is_origin_contract_valid(self, contract_origin):
        return contract_origin != 'sin_contrato'
    
    def _process_invoices_transfer(self, invoices_to_move, contract_origin, contract_destiny, 
                                 clientSelected, clientDestination, accountSelected, accountDestination,
                                 is_origin_contract):
        contract_repository = ContractRepository(self.session_manager)
        
        for invoice in invoices_to_move:
            self._process_single_invoice_transfer(
                invoice, contract_origin, contract_destiny, clientSelected, 
                clientDestination, accountSelected, accountDestination,
                is_origin_contract, contract_repository
            )
    
    def _process_single_invoice_transfer(self, invoice, contract_origin, contract_destiny,
                                       clientSelected, clientDestination, accountSelected, accountDestination,
                                       is_origin_contract, contract_repository):
        amount_to_bill = invoice.subtotal
        invoice_id = invoice.invoice_id
        
        self._validate_and_update_contract_balance(
            contract_destiny, contract_origin, amount_to_bill, is_origin_contract, contract_repository
        )
        
        self._update_invoice_customer(
            invoice_id, clientSelected, clientDestination, accountDestination
        )
        
        self._handle_contract_deletion_and_insertion(
            invoice, contract_origin, contract_destiny, is_origin_contract
        )
    
    def _validate_and_update_contract_balance(self, contract_destiny, contract_origin, amount_to_bill,
                                            is_origin_contract, contract_repository):
        available_to_bill, failed_contract_name = validate_balance_contract(
            contract_destiny, amount_to_bill, self.session_manager
        )
        
        if not available_to_bill:
            raise Exception(f"{ErrorCode.CONTRACT_BALANCE_ERROR.value}{failed_contract_name}")
        
        contract_repository.update_invoiced_amount_balance_contract(
            contract_destiny, amount_to_bill
        )
        
        if is_origin_contract:
            contract_repository.update_invoiced_amount_balance_contract(
                contract_origin, -amount_to_bill
            )
    
    def _update_invoice_customer(self, invoice_id, clientSelected, clientDestination, accountDestination):
        target_customer_id = self._determine_target_customer_id(
            clientSelected, clientDestination, accountDestination
        )
        
        stmt = (
            update(Invoices)
            .where(Invoices.invoice_id == invoice_id)
            .where(Invoices.customer_id == clientSelected)
            .values(
                customer_id=target_customer_id,
                updated_at=pendulum.now(tz=TZ)
            )
        )
        self.session_manager.session.exec(stmt)
        self.session_manager.session.commit()
    
    def _determine_target_customer_id(self, clientSelected, clientDestination, accountDestination):
        if self._is_no_destination_change(clientDestination, accountDestination):
            return clientSelected
        elif self._is_client_destination_only(clientDestination, accountDestination):
            return clientDestination
        elif self._is_both_destinations_set(clientDestination, accountDestination):
            return clientDestination
        return clientSelected
    
    def _is_no_destination_change(self, clientDestination, accountDestination):
        return clientDestination is None and accountDestination is None
    
    def _is_client_destination_only(self, clientDestination, accountDestination):
        return clientDestination is not None and accountDestination is None
    
    def _is_both_destinations_set(self, clientDestination, accountDestination):
        return clientDestination is not None and accountDestination is not None
    
    def _handle_contract_deletion_and_insertion(self, invoice, contract_origin, contract_destiny, is_origin_contract):
        if self._should_delete_origin_contract(contract_origin, is_origin_contract):
            self.session_manager.session.query(self.model).filter(
                self.model.invoice_id == invoice.invoice_id,
                self.model.contract_id == contract_origin
            ).delete()
        
        self._insert_new_contract_invoice(invoice, contract_destiny)
    
    def _should_delete_origin_contract(self, contract_origin, is_origin_contract):
        return contract_origin and is_origin_contract
    
    def _insert_new_contract_invoice(self, invoice, contract_destiny):
        prev_invoice_data = self._prepare_invoice_data(invoice)
        
        stmt_insert = (
            insert(ContractsInvoice)
            .values(contract_id=contract_destiny, **prev_invoice_data)
        )
        self.session_manager.session.exec(stmt_insert)
    
    def _prepare_invoice_data(self, invoice):
        percentage = self._get_invoice_percentage(invoice)
        
        return {
            'invoice_id': invoice.invoice_id,
            'contract_invoice_id': uuid7(),
            'total_amount': invoice.total,
            'subtotal_amount': invoice.subtotal,
            'object_status_id': invoice.object_status_id,
            'percentage': percentage,
        }
    
    def _get_invoice_percentage(self, invoice):
        return float(invoice.percentage) if hasattr(invoice, 'percentage') and invoice.percentage is not None else 0.0
    
    def _update_invoice_fixed_data(self, invoice_ids, clientSelected, clientDestination, accountSelected, accountDestination):
        invoice_fixed_data_records = self.session_manager.session.query(InvoiceFixData).filter(
            InvoiceFixData.invoice_id.in_(invoice_ids)
        ).all()
        
        if not invoice_fixed_data_records:
            return
        
        for invoice_fixed_data in invoice_fixed_data_records:
            self._update_single_invoice_fixed_data(
                invoice_fixed_data, clientSelected, clientDestination, accountSelected, accountDestination
            )
    
    def _update_single_invoice_fixed_data(self, invoice_fixed_data, clientSelected, clientDestination, accountSelected, accountDestination):
        invoice_fixed_data_id = invoice_fixed_data.invoice_fixed_data_id
        
        account = self._get_account_value(accountSelected, clientDestination)
        new_customer_integration_id = accountDestination if accountDestination else account
        customer = clientDestination if clientDestination else clientSelected
        
        destination_short_name = self._get_destination_short_name(customer)
        
        stmt = (
            update(InvoiceFixData)
            .where(InvoiceFixData.invoice_fixed_data_id == invoice_fixed_data_id)
            .values(
                customer_integration_id=new_customer_integration_id,
                customer_id=customer,
                short_name=destination_short_name,
                updated_at=pendulum.now(tz=TZ)
            )
        )
        self.session_manager.session.exec(stmt)
    
    def _get_account_value(self, accountSelected, clientDestination):
        return accountSelected if accountSelected and clientDestination is None else None
    
    def _get_destination_short_name(self, customer):
        return (
            self.session_manager.session
            .query(Customers.short_name)
            .filter(Customers.customer_id == customer)
            .scalar()
        )
