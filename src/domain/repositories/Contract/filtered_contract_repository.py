
import logging
import pendulum
from result import Err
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
        if filter.company_id and filter.customer_id and filter.year and filter.subsidiary_id and filter.customer_integration_id:
            stmt_contracts = select(Contract).where(
                Contract.customer_id == filter.customer_id,
                Contract.company_id == filter.company_id,
                Contract.subsidiary_id == filter.subsidiary_id,
                Contract.year == filter.year,
                Contract.customer_integration_id == filter.customer_integration_id

            )
        elif filter.company_id and filter.customer_id and filter.year and filter.subsidiary_id :
            stmt_contracts = select(Contract).where(
                Contract.customer_id == filter.customer_id,
                Contract.company_id == filter.company_id,
                Contract.subsidiary_id == filter.subsidiary_id,
                Contract.year == filter.year,
            )

            results_contracts = self.session_manager.session.exec(stmt_contracts).all()

            subquery = select(ContractsInvoice.invoice_id).scalar_subquery()

            stmt_invoices = select(Invoices).where(
                Invoices.customer_id == filter.customer_id,
                Invoices.company_id == filter.company_id,
                Invoices.subsidiary_id == filter.subsidiary_id,
                extract('year', Invoices.created_at) == filter.year,
                Invoices.invoice_id.not_in(subquery)
            )


            results_invoices = self.session_manager.session.exec(stmt_invoices).all()
   
        return self.get_invoices(results_contracts, results_invoices)

    
    def get_invoices(self, contracts_with_invoices, invoices_without_contract):
        results = []

        for contract in contracts_with_invoices:
            contract_ids = contract.contract_id

            invoice_stmt = select(ContractsInvoice.invoice_id).where(
                ContractsInvoice.contract_id == contract_ids
            )

            invoice_ids = self.session_manager.session.exec(invoice_stmt).all()

            if invoice_ids:
                invoice_details_stmt = (
                    select(Invoices, InvoiceClassification)
                    .join(InvoiceClassification, Invoices.invoice_id == InvoiceClassification.invoice_id)
                    .where(Invoices.invoice_id.in_(invoice_ids))
                )
                invoice_details = self.session_manager.session.exec(invoice_details_stmt).all()

                classified_invoices = self.get_classified_invoice_details(invoice_details)
                results.append({
                    'contract_id': contract.contract_id,
                    'contract_short_name': contract.short_name,
                    'invoices': classified_invoices
                })

        no_contract_invoices = []
        for invoice in invoices_without_contract:
            invoice_details_stmt = (
                select(Invoices, InvoiceClassification)
                .join(InvoiceClassification, Invoices.invoice_id == InvoiceClassification.invoice_id)
                .where(Invoices.invoice_id == invoice.invoice_id)
            )
            invoice_details = self.session_manager.session.exec(invoice_details_stmt).all()

            classified_invoices = self.get_classified_invoice_details(invoice_details)
            no_contract_invoices.extend(classified_invoices)  

        if no_contract_invoices:
            results.append({
                'contract_id': 'sin_contrato',
                'contract_short_name': 'SIN CONTRATO',
                'invoices': no_contract_invoices
            })

        return results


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
                'customer_integration_id': customer_integration_id

            })
        print('result_set',result_set)
        return result_set
