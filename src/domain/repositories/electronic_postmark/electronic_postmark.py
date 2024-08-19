import pendulum
from domain.entities.credit.credit import CfdisRelationship
from sqlmodel import select
from domain.entities.invoice.electronic_postmark import ElectronicPostmark
from domain.entities.credit.credit import CreditNote, CreditNoteFixedData
from domain.strategies.credit_note_strategy import CreditNoteStrategy
from domain.utils.constants import TZ
from domain.utils.query_builder import QueryBuilder, apply_strategies
from domain.entities.invoice.invoices import Invoices
from domain.entities.catalogs.cat_series import CatSeries
from domain.entities.invoice.invoice_fix_data import InvoiceFixData
from domain.entities.companies.company import Company
from domain.utils.formatted_folio import set_formatted_folio
from domain.utils.status_enums import DocumentTypes
from domain.utils.replace_to_str import replace_to_str
from domain.repositories.credit.credit import (
    CreditNoteRepository,
    CreditNoteFixedDataRepository,
)
from domain.repositories.invoice.invoice_repository import (
    InvoiceRepository,
    InvoiceFixDataRepository,
)


class ElectronicPostmarkRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def electronic_postmark_update(self, data: ElectronicPostmark, folio, user):
        table = ElectronicPostmark
        query_builder = QueryBuilder(table)
        conditions = [(ElectronicPostmark.document_name, data.document_name)]
        for column, value in conditions:
            query_builder.add_condition_if_present(column, value)
        query = query_builder.build()

        result_dict = self.session_manager.session.execute(query).mappings().one()
        result_instance = self.session_manager.session.get(
            ElectronicPostmark, result_dict["electronic_postmark_id"]
        )

        if result_instance:
            result_instance.uuid_postmark = data.uuid_postmark
            result_instance.postmark_date = str(data.postmark_date)
            result_instance.send_date = str(data.send_date)
            result_instance.last_answer_date = str(data.last_answer_date)
            result_instance.postmark = str(data.postmark)
            result_instance.error = str(data.error)
            result_instance.updated_at = pendulum.now(tz=TZ)
            result_instance.updated_by = user

        match replace_to_str(result_instance.cat_document_type_id):
            case DocumentTypes.FACTURA.value:
                invoice_repository = InvoiceRepository(Invoices, self.session_manager)
                invoice_fixed_data_repository = InvoiceFixDataRepository(
                    InvoiceFixData,
                    self.session_manager
                )
                query = invoice_repository.invoice_update_by_postmark(
                    result_dict["cfdi_id"], data.postmark_date, folio
                )

                fixed_datas = (
                    self.session_manager.session.execute(query).mappings().all()
                )

                formatted_folios = set_formatted_folio(
                    fixed_datas, result_instance.cat_document_type_id
                )
                for data in formatted_folios:
                    invoice_fixed_data_repository.update_by_postmark(data, user)
            case DocumentTypes.NOTA_CREDITO.value:
                credit_note_repository = CreditNoteRepository(self.session_manager)
                credit_note_fixed_repository = CreditNoteFixedDataRepository(
                    self.session_manager
                )
                query = credit_note_repository.update_by_postmark(
                    result_dict["cfdi_id"], data.postmark_date, folio, user
                )

                fixed_datas = (
                    self.session_manager.session.execute(query).mappings().all()
                )
                formatted_folios = set_formatted_folio(
                    fixed_datas, result_instance.cat_document_type_id
                )
                for data in formatted_folios:
                    credit_note_fixed_repository.update_by_postmark(data)

       
