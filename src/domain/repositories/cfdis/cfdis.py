from domain.entities.credit.credit import CfdisRelationship
from sqlmodel import select
from domain.entities.invoice.electronic_postmark import ElectronicPostmark
from domain.strategies.catalogs.companies_stratergy import CompanyStratergy
from domain.utils.query_builder import QueryBuilder, apply_strategies, configure_query
from domain.entities.invoice.invoices import Invoices, InvoiceFixData
from domain.entities.companies.company import Company
from domain.utils.formatted_folio import get_formatted_folio;

class CfdisRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def cfdi_get(self, data: ElectronicPostmark, folio):
        table = ElectronicPostmark

        query_builder = QueryBuilder(table)
        conditions = [(ElectronicPostmark.document_name, data.document_name)]
        for column, value in conditions:
            query_builder.add_condition_if_present(column, value)
        query = query_builder.build()

        result_dict = self.session_manager.session.execute(query).mappings().one()

        result_instance = self.session_manager.session.get(ElectronicPostmark, result_dict['electronic_postmark_id'])

        if result_instance:
            result_instance.uuid_postmark = data.uuid_postmark
            result_instance.postmark_date = data.postmark_date

            self.session_manager.session.commit()

        table = Invoices
        strategies = [CompanyStratergy()]
        query_builder = QueryBuilder(table)
        apply_strategies(query_builder, strategies, table)
        query_builder.add_select_columns(Invoices.invoice_id, Invoices, Company.short_name, )

        query_builder.add_condition_if_present(Invoices.invoice_id, result_dict['cfdi_id'])
        query = query_builder.build()
        invoice_results = self.session_manager.session.execute(query).mappings().all()

        for invoice_result in invoice_results:
            invoice_instance = self.session_manager.session.get(Invoices, invoice_result['invoice_id'])
            if invoice_instance:
                invoice_instance.date_invoice = data.postmark_date
                invoice_instance.folio = folio

        self.session_manager.session.commit()
        query = query_builder.build()
        invoice_res = self.session_manager.session.execute(query).mappings().all()
        
        invoice_instance.formatted_folio = get_formatted_folio(invoice_res)
        self.session_manager.session.commit()

    def cfdi_add_relationship(self, data: CfdisRelationship):
        self.session_manager.session.add(data)

    def cfdi_delete_relationship(self, cfdi_relationship_id):
        query = select(CfdisRelationship).where(CfdisRelationship.cfdi_relationship_id == cfdi_relationship_id)
        cfdi_relationship = self.session_manager.session.exec(query).one()

        self.session_manager.session.delete(cfdi_relationship)
        self.session_manager.session.commit()