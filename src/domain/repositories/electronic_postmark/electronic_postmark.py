import datetime
import logging
import time
import pendulum
from sqlalchemy import text
from domain.entities.credit.credit import CfdisRelationship
from sqlmodel import select
from uuid_extensions import uuid7
from domain.entities.invoice.electronic_postmark import ElectronicPostmark
from domain.entities.credit.credit import CreditNote, CreditNoteFixedData
from domain.strategies.credit_note_strategy import CreditNoteStrategy
from domain.utils.constants import TZ, ErrorCode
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

logger = logging.getLogger(__name__)
class ElectronicPostmarkRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager
    
    def electronic_postmark_update(self, data: ElectronicPostmark, folio, user):
        table = ElectronicPostmark
        query_builder = QueryBuilder(table)
        conditions = [(ElectronicPostmark.electronic_postmark_id, data.electronic_postmark_id)]
        for column, value in conditions:
            query_builder.add_condition_if_present(column, value)
        query = query_builder.build()

        result_dict = self.session_manager.session.execute(query).mappings().one()
        result_instance = self.session_manager.session.get(
            ElectronicPostmark, result_dict["electronic_postmark_id"]
        )
        
        try:
            postmarket = False
            if data.error is None or data.error == '':
                postmarket = True
            else:    
                result_instance.error = str(data.error)

            if postmarket is True:
                if result_instance:
                    result_instance.document_name = str(data.document_name)
                    result_instance.send_date = "9999-01-01" if not data.send_date or data.send_date == None else data.send_date
                    result_instance.last_answer_date = "9999-01-01" if not data.last_answer_date or data.last_answer_date == None else data.last_answer_date
                    result_instance.cat_document_type_id = "" if not data.cat_document_type_id or data.cat_document_type_id == None else data.cat_document_type_id
                    result_instance.country = str(data.country)
                    result_instance.operation_type = data.operation_type
                    result_instance.uuid_postmark = str(data.uuid_postmark)
                    result_instance.postmark_date = "9999-01-01" if not data.postmark_date or data.postmark_date == 'None' else data.postmark_date
                    result_instance.updated_at = pendulum.now(tz=TZ)
                    result_instance.updated_by = user
            else:
                if result_instance:
                    result_instance.document_name = str(data.document_name)
                    result_instance.send_date = "9999-01-01" if not data.send_date or data.send_date == None else data.send_date
                    result_instance.last_answer_date = "9999-01-01" if not data.last_answer_date or data.last_answer_date == None else data.last_answer_date
                    result_instance.cat_document_type_id = str(data.cat_document_type_id)
                    result_instance.error = "" if not data.error or data.error == None else str(data.error)
                    result_instance.country = str(data.country)
                    result_instance.operation_type = data.operation_type
                    result_instance.updated_at = pendulum.now(tz=TZ)
                    result_instance.updated_by = user

                    raise Exception(f"{ErrorCode.ERROR_MASSAGE_POSTMARK_STAMPED.value}")

        except Exception as e:
            logger.error(f"Unexpected error: {str(e)}")
 
        try:
            match replace_to_str(result_instance.cat_document_type_id):
                
                case DocumentTypes.FACTURA.value:
                    if postmarket is True:
                        invoice_repository = InvoiceRepository(Invoices, self.session_manager)
                        invoice_fixed_data_repository = InvoiceFixDataRepository(
                            InvoiceFixData, self.session_manager
                        )
                      
                        if folio or folio is not None:
                            query = invoice_repository.invoice_update_by_postmark(
                                result_dict["cfdi_id"], result_instance.postmark_date, folio, user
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
                    if postmarket is True:
                        credit_note_repository = CreditNoteRepository(self.session_manager)
                        credit_note_fixed_repository = CreditNoteFixedDataRepository(
                            self.session_manager
                        )
                        query = credit_note_repository.update_by_postmark(
                            result_dict["cfdi_id"], result_instance.postmark_date, folio, user
                        )

                        fixed_datas = (
                            self.session_manager.session.execute(query).mappings().all()
                        )
                        formatted_folios = set_formatted_folio(
                            fixed_datas, result_instance.cat_document_type_id
                        )

                        for data in formatted_folios:
                            credit_note_fixed_repository.update_by_postmark(data)
        except Exception as e:
            logger.error(f"Unexpected error: {str(e)}") 
        
    def get_postmarked_document(self, cfdi_id):
        try:
            table = ElectronicPostmark
            query_builder = QueryBuilder(table)
            query_builder.add_select_columns(ElectronicPostmark.cat_document_type_id, ElectronicPostmark)
            query_builder.add_condition_if_present(ElectronicPostmark.cfdi_id, cfdi_id)
            query = query_builder.build()
            electronic_postark_results = self.session_manager.session.execute(query).mappings().all()

            for invoice_fixed_data_result in electronic_postark_results:
                if invoice_fixed_data_result:
                    cat_document_type_id = invoice_fixed_data_result['cat_document_type_id']
                    match replace_to_str(cat_document_type_id):
                        case DocumentTypes.FACTURA.value:
                            table = InvoiceFixData
                            query_builder = QueryBuilder(table)
                            query_builder.add_select_columns(InvoiceFixData.formatted_folio, InvoiceFixData)
                            query_builder.add_condition_if_present(InvoiceFixData.invoice_id, cfdi_id)
                            query = query_builder.build()
                            invoice_formatted_folio_results = self.session_manager.session.execute(query).mappings().one()
                            return invoice_formatted_folio_results

                        case DocumentTypes.NOTA_CREDITO.value:
                            table = CreditNoteFixedData
                            query_builder = QueryBuilder(table)
                            query_builder.add_select_columns(CreditNoteFixedData.formatted_folio, CreditNoteFixedData)
                            query_builder.add_condition_if_present(CreditNoteFixedData.credit_note_id, cfdi_id)
                            query = query_builder.build()
                            credit_note_formatted_folio_results = self.session_manager.session.execute(query).mappings().one()
                            return credit_note_formatted_folio_results
        except Exception as e:
            logger.error(f"Unexpected error: {str(e)}") 
                
    def get_tracking_folio_next(self):
        try:
            result = self.session_manager.session.execute(
                text('SELECT nextval(\'"BILLING-COLLECT"."SEQ_ELECTRONIC_POSTMARK"\');')
            )
            next_val = result.fetchone()[0]
            return next_val
        except Exception as e:
            logger.error(f"Unexpected error: {str(e)}")
        return None

    def generate_electronic_postmark_data(self, id, document_type_id):
        electronic_next_val = self.get_tracking_folio_next()
        if electronic_next_val is None:
            raise ValueError("Failed to get the next tracking folio value")

        tracking_folio = int(electronic_next_val)
        uuid_postmark = uuid7()

        data_electronic_postmark = {
            "electronic_postmark_id": str(uuid_postmark),
            "cfdi_id": str(id),
            "postmark_backup_id": str(uuid_postmark),
            "tracking_folio": str(tracking_folio),
            "cat_document_type_id": str(document_type_id),
        }

        electronic_postmark = ElectronicPostmark(
            electronic_postmark_id=data_electronic_postmark["electronic_postmark_id"],
            cfdi_id=data_electronic_postmark["cfdi_id"],
            postmark_backup_id=data_electronic_postmark["postmark_backup_id"],
            tracking_folio=data_electronic_postmark["tracking_folio"],
            cat_document_type_id=data_electronic_postmark["cat_document_type_id"],
        )

        self.session_manager.session.add(electronic_postmark)
        self.session_manager.session.commit()

        return data_electronic_postmark, electronic_next_val
    

    
