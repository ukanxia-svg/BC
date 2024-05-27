from domain.entities.credit.credit import CfdisRelationship
from sqlmodel import select
from domain.entities.invoice.electronic_postmark import ElectronicPostmark
from domain.entities.credit.credit import CreditNote, CreditNoteFixedData
from domain.strategies.invoice_strategy import InvoiceStrategy
from domain.strategies.credit_note_strategy import CreditNoteStrategy
from domain.utils.query_builder import QueryBuilder, apply_strategies
from domain.entities.invoice.invoices import Invoices
from domain.entities.catalogs.cat_series import CatSeries
from domain.entities.invoice.invoice_fix_data import InvoiceFixData
from domain.entities.companies.company import Company
from domain.utils.formatted_folio import get_formatted_folio;
from domain.utils.status_enums import DocumentTypes
from domain.utils.replace_to_str import replace_to_str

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

        if(replace_to_str(result_instance.document_type_id) == DocumentTypes.FACTURA.value):
            table = Invoices
            query_builder = QueryBuilder(table)
            query_builder.add_select_columns(Invoices.invoice_id, Invoices)

            query_builder.add_condition_if_present(Invoices.invoice_id, result_dict['cfdi_id'])
            query = query_builder.build()
            invoice_results = self.session_manager.session.execute(query).mappings().all()
            invoice_id=None
            for invoice_result in invoice_results:
                invoice_instance = self.session_manager.session.get(Invoices, invoice_result['invoice_id'])
                invoice_id=invoice_result['invoice_id']
                if invoice_instance:
                    invoice_instance.date_invoice = data.postmark_date
                    invoice_instance.folio = folio

            self.session_manager.session.commit()
            query = query_builder.build()
            
            table = InvoiceFixData
            strategies = [InvoiceStrategy()]
            query_builder = QueryBuilder(table)

            apply_strategies(query_builder, strategies, table)
            query_builder.add_join(
                Company,
                Invoices.company_id == Company.company_id,
                is_outer=True,
            )
            query_builder.add_join(
                CatSeries,
                Invoices.company_id == CatSeries.company_id,
                is_outer=True,
            )
            query_builder.add_select_columns(Invoices.folio, InvoiceFixData, Company.short_name, CatSeries.short_name)
            query_builder.add_condition_if_present(Invoices.invoice_id, invoice_id)
            query = query_builder.build()

            fixed_datas = self.session_manager.session.execute(query).mappings().all()
            
            formatted_folios = get_formatted_folio(fixed_datas, result_instance.document_type_id)
            for data in formatted_folios:
                query = select(InvoiceFixData).where(InvoiceFixData.invoice_fixed_data_id == data.InvoiceFixData.invoice_fixed_data_id)
                deletedData = self.session_manager.session.exec(query).one()

                self.session_manager.session.delete(deletedData)
                self.session_manager.session.add(data.InvoiceFixData)
        elif(replace_to_str(result_instance.document_type_id) == DocumentTypes.NOTA_CREDITO.value):
            table = CreditNote
            query_builder = QueryBuilder(table)
            query_builder.add_select_columns(CreditNote.credit_note_id, CreditNote)

            query_builder.add_condition_if_present(CreditNote.credit_note_id, result_dict['cfdi_id'])
            query = query_builder.build()
            credit_results = self.session_manager.session.execute(query).mappings().all()
            credit_id = None
            for credit_result in credit_results:
                credit_instance = self.session_manager.session.get(CreditNote, credit_result['credit_note_id'])
                credit_id = credit_result['credit_note_id']
                if credit_instance:
                    credit_instance.credit_note_date = data.postmark_date
                    credit_instance.number = folio

            self.session_manager.session.commit()
            query = query_builder.build()
            
            table = CreditNoteFixedData
            strategies = [CreditNoteStrategy()]
            query_builder = QueryBuilder(table)

            apply_strategies(query_builder, strategies, table)
            query_builder.add_join(
                Company,
                CreditNote.company_id == Company.company_id,
                is_outer=True,
            )
            query_builder.add_join(
                CatSeries,
                CreditNote.company_id == CatSeries.company_id,
                is_outer=True,
            )
            query_builder.add_select_columns(CreditNote.number, CreditNoteFixedData, Company.short_name, CatSeries.short_name)
            query_builder.add_condition_if_present(CreditNote.credit_note_id, credit_id)
            query = query_builder.build()

            fixed_datas = self.session_manager.session.execute(query).mappings().all()
            
            formatted_folios = get_formatted_folio(fixed_datas, result_instance.document_type_id)
            for data in formatted_folios:
                query = select(CreditNoteFixedData).where(
                    CreditNoteFixedData.credit_note_fixed_data_id == data.CreditNoteFixedData.credit_note_fixed_data_id
                )
                deletedData = self.session_manager.session.exec(query).one()

                self.session_manager.session.delete(deletedData)
                self.session_manager.session.add(data.CreditNoteFixedData)

        self.session_manager.session.commit()

    def cfdi_add_relationship(self, data: CfdisRelationship):
        self.session_manager.session.add(data)

    def cfdi_delete_relationship(self, cfdi_relationship_id):
        query = select(CfdisRelationship).where(CfdisRelationship.cfdi_relationship_id == cfdi_relationship_id)
        cfdi_relationship = self.session_manager.session.exec(query).one()

        self.session_manager.session.delete(cfdi_relationship)
        self.session_manager.session.commit()