import datetime
import logging
import time
import pendulum
from sqlalchemy import text
from domain.entities.credit.credit import CfdisRelationship
from sqlmodel import select, and_, desc
from uuid_extensions import uuid7
from domain.utils.status_enums import Generico, StatusClient
from domain.entities.invoice.electronic_postmark import ElectronicPostmark
from domain.entities.credit.credit import CreditNote, CreditNoteFixedData
from domain.utils.constants import TZ, ErrorCode, OperationType, SCHEMA_BILLING, SEQ_ELECTRONIC_POSTMARK
from domain.utils.data_sanitization_utils import deep_type_to_string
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
from domain.entities.customers.shared_customers import SharedCustomers
from domain.utils.constants import Subsidiaries
from domain.repositories.payment_supplement.payment_supplement import PaymentComplementRepository
from domain.entities.invoice.invoice_request import InvoiceRequest
from domain.entities.payments.payment_supplement_fixed_data import PaymentSupplementFixedData
from infrastructure.repositories.sequences.secuence_repository import SequenceRepository

logger = logging.getLogger(__name__)
class ElectronicPostmarkRepository:
    
    VALID_OPERATIONS = {
        OperationType.ALTA.value,
        OperationType.BAJA.value,
        OperationType.REVIVIR.value,
    }
    
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def electronic_postmark_update(self, data: ElectronicPostmark, folio, user, status_container):
        """
        Actualiza electronic postmark y procesa según tipo de documento.
        """
        logger.info(f"Updating electronic postmark with data: {deep_type_to_string(data)}")
        
        # Obtener y validar electronic postmark existente
        electronic_postmark_instance = self._get_and_validate_postmark(data.electronic_postmark_id)
        
        # Actualizar datos del postmark
        postmarket = self._update_postmark_data(electronic_postmark_instance, data, user)
        
        # Procesar según tipo de documento si hay postmark válido
        if postmarket and folio is not None:
            self._process_document_by_type(
                electronic_postmark_instance, folio, user, data, status_container
            )

    def get_postmarked_document(self, electronic_postmark_id):
        try:
            table = ElectronicPostmark
            query_builder = QueryBuilder(table)
            query_builder.add_select_columns(ElectronicPostmark.cfdi_id, ElectronicPostmark.cat_document_type_id, ElectronicPostmark.uuid_postmark, 
                                             ElectronicPostmark.error, ElectronicPostmark)
            query_builder.add_condition_if_present(ElectronicPostmark.electronic_postmark_id, electronic_postmark_id)
            query = query_builder.build()
            electronic_postark_results = self.session_manager.session.execute(query).mappings().all()

            for electronic_postmark_data_result in electronic_postark_results:
                if electronic_postmark_data_result:
                    cfdi_id = electronic_postmark_data_result['cfdi_id']
                    cat_document_type_id = electronic_postmark_data_result['cat_document_type_id']
                    uuid_postmark = electronic_postmark_data_result['uuid_postmark']
                    error = electronic_postmark_data_result['error']

                    if replace_to_str(uuid_postmark):
                        match replace_to_str(cat_document_type_id):
                            case DocumentTypes.FACTURA.value:
                                table = InvoiceFixData
                                query_builder = QueryBuilder(table)
                                query_builder.add_select_columns(InvoiceFixData.formatted_folio, InvoiceFixData)
                                query_builder.add_condition_if_present(InvoiceFixData.invoice_id, cfdi_id)
                                query = query_builder.build()
                                invoice_formatted_folio = self.session_manager.session.execute(query).mappings().one()
                                return invoice_formatted_folio, error

                            case DocumentTypes.NOTA_CREDITO.value:
                                table = CreditNoteFixedData
                                query_builder = QueryBuilder(table)
                                query_builder.add_select_columns(CreditNoteFixedData.formatted_folio, CreditNoteFixedData)
                                query_builder.add_condition_if_present(CreditNoteFixedData.credit_note_id, cfdi_id)
                                query = query_builder.build()
                                credit_note_formatted_folio = self.session_manager.session.execute(query).mappings().one()
                                return credit_note_formatted_folio, error

                            case DocumentTypes.COMPLEMENTO_DE_PAGO.value:
                                table = PaymentSupplementFixedData
                                query_builder = QueryBuilder(table)
                                query_builder.add_select_columns(PaymentSupplementFixedData.formatted_folio, PaymentSupplementFixedData)
                                query_builder.add_condition_if_present(PaymentSupplementFixedData.payment_supplement_id, cfdi_id)
                                query = query_builder.build()
                                payment_supplement_formatted_folio = self.session_manager.session.execute(query).mappings().one()
                                return payment_supplement_formatted_folio, error
        except Exception as e:
            logger.error(f"Failed to get the postmarked document track: {str(e)}") 

    def generate_electronic_postmark_data(self, cfdi_id, document_type_id, operation_type = "ALTA"):
        # 1. Validación de tipo de operación
        if operation_type not in self.VALID_OPERATIONS:
            raise ValueError(f"Unsupported operation_type: {operation_type!r}")

        # 2. Inicializar valores
        postmark_data: dict = {}
        next_val: str | None = None
        new_postmark = None

        # 3. En alta y baja, generar folio y objeto base
        if operation_type in {OperationType.ALTA.value, OperationType.BAJA.value}:
            seq_repo = SequenceRepository()
            next_val = seq_repo.get_nextval(SEQ_ELECTRONIC_POSTMARK)
            
            if not next_val:
                raise ValueError("Failed to get the next tracking folio value")

            tracking_folio = int(next_val)
            generated_id = uuid7()
            postmark_data = {
                "electronic_postmark_id": str(generated_id),
                "cfdi_id": cfdi_id,
                "tracking_folio": str(tracking_folio),
                "cat_document_type_id": document_type_id
            }

            new_postmark = ElectronicPostmark(
                **postmark_data,
                operation_type=operation_type,
                object_status_id=Generico.ACTIVO.value,
            )

            if operation_type == OperationType.BAJA.value:
            # Desactiva ALTA activa y hereda metadatos si existe
                alta = self.session_manager.session.exec(
                    select(ElectronicPostmark).where(
                        and_(
                            ElectronicPostmark.cfdi_id == cfdi_id,
                            ElectronicPostmark.operation_type == OperationType.ALTA.value,
                            ElectronicPostmark.object_status_id == Generico.ACTIVO.value,
                        )
                    )
                ).first()

                if alta:
                    alta.object_status_id = Generico.INACTIVO.value
                    new_postmark.uuid_postmark = alta.uuid_postmark
                    new_postmark.document_name = alta.document_name
                # Registrar la nueva BAJA activa
                self.session_manager.session.add(new_postmark)

        # 3.5 REVIVIR: inactiva BAJA activa y reactiva ALTA
        elif operation_type == OperationType.REVIVIR.value:
            self._deactivate_postmark(cfdi_id, OperationType.BAJA.value)
            self._activate_postmark(cfdi_id)


            # new_postmark = ElectronicPostmark(
            #     **postmark_data,
            #     operation_type=operation_type,
            #     object_status_id=Generico.ACTIVO.value,
            # )

        # # 4. Lógica por tipo
        # match operation_type:
        #     case OperationType.ALTA.value:
        #         # Inactivar ALTA previa y persistir nueva ALTA
        #         self.session_manager.session.add(new_postmark)

        #     case OperationType.BAJA.value:
        #         # BAJA: inactivar ALTA, copiar datos de ALTA a BAJA y persistir
        #         alt = self.session_manager.session.exec(
        #             select(ElectronicPostmark).where(
        #                 and_(ElectronicPostmark.cfdi_id == cfdi_id,
        #                       ElectronicPostmark.operation_type == OperationType.ALTA.value)
        #             )
        #         ).one()
        #         alt.object_status_id = Generico.INACTIVO.value

        #         new_postmark.uuid_postmark = alt.uuid_postmark
        #         new_postmark.document_name = alt.document_name
        #         self.session_manager.session.add(new_postmark)

        #     case OperationType.REVIVIR.value:
        #         # REVIVIR: inactiva BAJA activa y reactiva ALTA
        #         self._deactivate_postmark(cfdi_id, OperationType.BAJA.value)
        #         self._activate_postmark(cfdi_id)

        return postmark_data, next_val
    
    def _activate_postmark(self, cfdi_id: str):
        """Marca como activo el registro ALTA existente"""
        alta = self.session_manager.session.exec(
            select(ElectronicPostmark).where(
                and_(ElectronicPostmark.cfdi_id == cfdi_id,
                      ElectronicPostmark.operation_type == OperationType.ALTA.value)
            )
        ).first()
        if alta:
            alta.object_status_id = Generico.ACTIVO.value

    def _deactivate_postmark(self, cfdi_id: str, source: str):
        """Marca como inactivo el postmark de 'source'"""
        record = self.session_manager.session.exec(
            select(ElectronicPostmark).where(
                and_(ElectronicPostmark.cfdi_id == cfdi_id,
                      ElectronicPostmark.operation_type == source,
                      ElectronicPostmark.object_status_id == Generico.ACTIVO.value)
            )
        ).first()
        if record:
            record.object_status_id = Generico.INACTIVO.value
    

    def get_cfdi_id_by_tracking_folio(self, folio):
        return self.session_manager.session.query(ElectronicPostmark).filter(ElectronicPostmark.tracking_folio.in_(folio)).all()
    
    def get_tracking_folio_by_cfdi_id(self, cfdi_id):
        statement = select(ElectronicPostmark.tracking_folio).where(
            ElectronicPostmark.cfdi_id == cfdi_id).order_by(
                desc(ElectronicPostmark.tracking_folio))
        result = self.session_manager.session.exec(statement).first()
        return result if result else ""
    
    def get_customer_from_electronic_postmark(self, id, document_type = None):
        query = (
            select(ElectronicPostmark.cfdi_id, SharedCustomers.customer_id)
            .join(Invoices, Invoices.invoice_id == ElectronicPostmark.cfdi_id)
            .join(SharedCustomers, 
                and_(
                    SharedCustomers.customer_id == Invoices.customer_id,
                    SharedCustomers.subsidiary_id == Subsidiaries.NACIONAL.value,
                    SharedCustomers.object_status_id.in_([StatusClient.ACTIVO.value, StatusClient.PROSPECTO.value])
                )
            )
            .where( and_( ElectronicPostmark.uuid_postmark == id, ElectronicPostmark.object_status_id == Generico.ACTIVO.value))
        )

        if document_type:
            query = query.where(ElectronicPostmark.cat_document_type_id == document_type)

        result = self.session_manager.session.exec(query).first()
        
        return result if result else ""
        
    def _get_and_validate_postmark(self, electronic_postmark_id):
        """Obtiene y valida la existencia del electronic postmark."""
        table = ElectronicPostmark
        query_builder = QueryBuilder(table)
        
        conditions = [(ElectronicPostmark.electronic_postmark_id, electronic_postmark_id)]
        for column, value in conditions:
            query_builder.add_condition_if_present(column, value)
        query = query_builder.build()

        result_dict = self.session_manager.session.execute(query).mappings().one()
        electronic_postmark_instance = self.session_manager.session.get(
            ElectronicPostmark, result_dict["electronic_postmark_id"]
        )

        if not electronic_postmark_instance:
            raise Exception(f"{ErrorCode.ERROR_MESSAGE_POSTMARK_STAMPED.value}")
        
        # Guardar cfdi_id para uso posterior
        electronic_postmark_instance.cfdi_id = result_dict["cfdi_id"]
        
        return electronic_postmark_instance


    def _update_postmark_data(self, electronic_postmark_instance, data, user):
        """Actualiza los datos del postmark y retorna si es válido."""
        postmarket = self._is_valid_postmark(data)
        
        electronic_postmark_instance.uuid_postmark = self._safe_string_conversion(data.uuid_postmark)
        electronic_postmark_instance.postmark = self._safe_string_conversion(data.postmark, default="")
        electronic_postmark_instance.postmark_date = self._safe_date_conversion(data.postmark_date)
        electronic_postmark_instance.error = self._safe_string_conversion(data.error, default="")
        electronic_postmark_instance.document_name = str(data.document_name)
        electronic_postmark_instance.send_date = data.send_date
        electronic_postmark_instance.last_answer_date = str(data.last_answer_date)
        electronic_postmark_instance.cat_document_type_id = self._get_safe_document_type_id(electronic_postmark_instance)
        electronic_postmark_instance.country = str(data.country)
        electronic_postmark_instance.operation_type = data.operation_type
        electronic_postmark_instance.updated_at = pendulum.now(tz=TZ)
        electronic_postmark_instance.updated_by = user
        
        return postmarket


    def _is_valid_postmark(self, data):
        """Determina si el postmark es válido para procesamiento."""
        return (data.uuid_postmark is not None and 
                data.uuid_postmark != '' and 
                (data.error is None or data.error == ''))


    def _safe_string_conversion(self, value, default=None):
        """Convierte de forma segura un valor a string."""
        if not value or value is None:
            return default
        return str(value)


    def _safe_date_conversion(self, date_value):
        """Convierte de forma segura un valor de fecha."""
        if not date_value or date_value is None:
            return ""
        return date_value


    def _get_safe_document_type_id(self, electronic_postmark_instance):
        """Obtiene de forma segura el document_type_id."""
        doc_type = electronic_postmark_instance.cat_document_type_id
        return "" if not doc_type or doc_type == '' else doc_type


    def _process_document_by_type(self, electronic_postmark_instance, folio, user, data, status_container):
        """Procesa el documento según su tipo."""
        document_type = replace_to_str(electronic_postmark_instance.cat_document_type_id)
        cfdi_id = electronic_postmark_instance.cfdi_id
        
        document_processors = {
            DocumentTypes.FACTURA.value: self._process_invoice,
            DocumentTypes.NOTA_CREDITO.value: self._process_credit_note,
            DocumentTypes.COMPLEMENTO_DE_PAGO.value: self._process_payment_complement
        }
        
        processor = document_processors.get(document_type)
        if processor:
            processor(cfdi_id, folio, user, data, status_container)
        else:
            logger.error(f"Unsupported document type: {document_type}")


    def _process_invoice(self, cfdi_id, folio, user, data, status_container):
        """Procesa una factura."""
        invoice_repository = InvoiceRepository(Invoices, self.session_manager)
        invoice_fixed_data_repository = InvoiceFixDataRepository(
            InvoiceFixData, self.session_manager
        )
        
        query = invoice_repository.invoice_update_by_postmark(
            cfdi_id, folio, user, data.operation_type, data.last_answer_date
        )

        fixed_datas = self.session_manager.session.execute(query).mappings().all()
        
        formatted_folios = set_formatted_folio(
            fixed_datas, DocumentTypes.FACTURA.value
        )
        
        for folio_data in formatted_folios:
            invoice_fixed_data_repository.update_by_postmark(folio_data, user)
        
        status_container["object_status_id"] = invoice_repository.get_invoice_status(cfdi_id)


    def _process_credit_note(self, cfdi_id, folio, user, data, status_container):
        """Procesa una nota de crédito."""
        credit_note_repository = CreditNoteRepository(self.session_manager)
        credit_note_fixed_repository = CreditNoteFixedDataRepository(self.session_manager)
        
        query = credit_note_repository.update_by_postmark(
            cfdi_id, data.last_answer_date, folio, user, data.operation_type
        )

        fixed_datas = self.session_manager.session.execute(query).mappings().all()
        
        formatted_folios = set_formatted_folio(
            fixed_datas, DocumentTypes.NOTA_CREDITO.value
        )

        for folio_data in formatted_folios:
            credit_note_fixed_repository.update_by_postmark(folio_data)
        
        status_container["object_status_id"] = credit_note_repository.get_credit_note_status(cfdi_id)


    def _process_payment_complement(self, cfdi_id, folio, user, data, status_container):
        """Procesa un complemento de pago."""
        payment_complement_repository = PaymentComplementRepository(self.session_manager)
        payment_complement_repository.update_payment_supplement_by_postmark(data.as_dict(), folio)
