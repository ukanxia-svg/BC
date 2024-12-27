
import logging
import pendulum
from result import Err
from sqlmodel import and_, or_

from sqlalchemy import Table, MetaData, distinct, text
from sqlalchemy.orm import aliased
from sqlmodel import Session, select, func, extract
from ..base_repository import BaseRepository
from domain.entities.contracts.contracts import Contract
from domain.entities.contracts.contracts_invoice import ContractsInvoice
from domain.entities.invoice.invoices import Invoices
from domain.entities.invoice.invoice_classification import InvoiceClassification
from domain.entities.catalogs.cat_invoicing_types import CatInvoicingTypes
from domain.entities.catalogs.cat_invoice_subcategories import CatInvoiceSubTypes
from domain.entities.catalogs.cat_payment_invoice import CatPaymentInvoice
from domain.entities.catalogs.cat_status import CatStatus
from domain.entities.catalogs.object_status import ObjectStatus
from domain.entities.invoice.invoice_fix_data import InvoiceFixData
# from domain.entities.invoice.invoice_fix_data import InvoiceFixData

from domain.entities.filter import (
    FilterContractsByCompanyClientYear
)

class FilteredContractRepository(BaseRepository):
    def __init__(self, model, session) -> None:
        super().__init__(model, session)
        self.metadata = MetaData()
        self.session_manager = session

    def get_contracts_by_company_client_year(self, filter: FilterContractsByCompanyClientYear):
        base_contract_conditions = [
            Contract.customer_id == filter.customer_id,
            Contract.company_id == filter.company_id,
            Contract.subsidiary_id == filter.subsidiary_id,
            Contract.year == filter.year,
        ]
        if filter.customer_integration_id is not None:
            base_contract_conditions.append(
                Contract.customer_integration_id == filter.customer_integration_id
            )
        else:
            base_contract_conditions.append(
                Contract.customer_integration_id == None
            )

        stmt_contracts = select(Contract).where(*base_contract_conditions)
        results_contracts = self.session_manager.session.exec(stmt_contracts).all()
        contracts_list = [{'contract_id': contract.contract_id, 'contract_short_name': contract.short_name} for contract in results_contracts]

        base_invoice_conditions = [
            Invoices.customer_id == filter.customer_id,
            Invoices.company_id == filter.company_id,
            Invoices.subsidiary_id == filter.subsidiary_id,
            extract('year', Invoices.created_at) == filter.year,
        ]
        if filter.customer_integration_id:
            base_invoice_conditions.append(
                InvoiceFixData.customer_integration_id == filter.customer_integration_id
            )

        subquery_contracts_invoice = select(ContractsInvoice.invoice_id)

        stmt_invoices = (
            select(Invoices.invoice_id)
            .join(InvoiceFixData, Invoices.invoice_id == InvoiceFixData.invoice_id)
            .where(
                *base_invoice_conditions,
                Invoices.invoice_id.not_in(subquery_contracts_invoice)
            )
        )

        results_invoices = self.session_manager.session.exec(stmt_invoices).all()

        if results_invoices:
            contracts_list.append({
                'contract_id': 'sin_contrato',
                'contract_short_name': 'SIN CONTRATO'
            })
        return contracts_list


    def get_invoices_by_contract_id(self, contract_id, filter: FilterContractsByCompanyClientYear = None):
        session = self.session_manager.session

        if contract_id == 'sin_contrato':
            if not filter:
                raise ValueError('Filter must be provided when fetching invoices without contract')

            invoice_ids_stmt = (
                select(Invoices.invoice_id)
                .join(InvoiceFixData, Invoices.invoice_id == InvoiceFixData.invoice_id)
                .outerjoin(ContractsInvoice, Invoices.invoice_id == ContractsInvoice.invoice_id)
                .where(
                    Invoices.customer_id == filter.customer_id,
                    Invoices.company_id == filter.company_id,
                    Invoices.subsidiary_id == filter.subsidiary_id,
                    extract('year', Invoices.created_at) == filter.year,
                    (InvoiceFixData.customer_integration_id == filter.customer_integration_id
                     if filter.customer_integration_id is not None
                     else InvoiceFixData.customer_integration_id.is_(None)),
                    ContractsInvoice.invoice_id.is_(None)
                )
            )

            invoice_ids = [row for row in session.exec(invoice_ids_stmt)]

            if not invoice_ids:
                return []

            stmt_invoices = (
                select(Invoices, InvoiceClassification)
                .join(InvoiceClassification, Invoices.invoice_id == InvoiceClassification.invoice_id)
                .where(Invoices.invoice_id.in_(invoice_ids))
            )

            results_invoices = session.exec(stmt_invoices).all()
            invoice_classification_list = [(inv, clsf) for inv, clsf in results_invoices]

            details_map = self.get_classified_invoice_details(invoice_classification_list)
            return list(details_map.values()) if hasattr(details_map, 'values') else details_map

        else:
            subq_contract = select(ContractsInvoice.invoice_id).where(ContractsInvoice.contract_id == contract_id)
            stmt_invoices = (
                select(Invoices, InvoiceClassification)
                .join(InvoiceClassification, Invoices.invoice_id == InvoiceClassification.invoice_id)
                .where(Invoices.invoice_id.in_(subq_contract))
            )

            results_invoices = session.exec(stmt_invoices).all()
            invoice_classification_list = [(inv, clsf) for inv, clsf in results_invoices]

            details_map = self.get_classified_invoice_details(invoice_classification_list)
            return list(details_map.values()) if hasattr(details_map, 'values') else details_map

    
    def get_classified_invoice_details(self, invoice_details):
        result_set = []
        for invoice, classification in invoice_details:
            cat_invoice_type_name = self.session_manager.session.exec(
                select(CatInvoicingTypes.short_name).where(
                    CatInvoicingTypes.cat_invoice_type_id == classification.cat_invoice_type_id
                )
            ).first()

            cat_invoice_subcategory_name = self.session_manager.session.exec(
                select(CatInvoiceSubTypes.short_name).where(
                    CatInvoiceSubTypes.cat_invoice_subcategory_id == classification.cat_invoice_subcategory_id
                )
            ).first()

            cat_payment_invoice_name = self.session_manager.session.exec(
                select(CatPaymentInvoice.short_name).where(
                    CatPaymentInvoice.cat_payment_invoice_id == classification.cat_payment_invoice_id
                )
            ).first()

            invoice_status = self.session_manager.session.exec(
                select(ObjectStatus.cat_status_id).where(
                    ObjectStatus.object_status_id == invoice.object_status_id
                )
            ).first()
            object_status_name_result = self.session_manager.session.exec(
                 select(CatStatus.short_name).where(
                     CatStatus.cat_status_id == invoice_status
                )
            ).first()
            formatted_folio = self.session_manager.session.exec(
                select(InvoiceFixData.formatted_folio).where(
                    InvoiceFixData.invoice_id == invoice.invoice_id
                )
            ).first()
            customer_integration_id = self.session_manager.session.exec(
                select(InvoiceFixData.customer_integration_id).where(
                    InvoiceFixData.invoice_id == invoice.invoice_id
                )
            ).first()

            result_set.append({
                'invoice_id': invoice.invoice_id,
                'subtotal': invoice.subtotal,
                'folio': formatted_folio,
                'objecto_status_id_short_name': object_status_name_result,
                'cat_invoice_type_short_name': cat_invoice_type_name,
                'cat_invoice_subcategory_short_name': cat_invoice_subcategory_name,
                'cat_payment_invoice_short_name': cat_payment_invoice_name,
                'customer_integration_id': customer_integration_id,

            })
        return result_set
