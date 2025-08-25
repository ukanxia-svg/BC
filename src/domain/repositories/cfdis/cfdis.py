import pendulum
from sqlmodel import select
from domain.utils.constants import TZ
from domain.entities.credit.credit import CfdisRelationship
from domain.entities.invoice.electronic_postmark import ElectronicPostmark
from domain.entities.catalogs.cat_motivocancelacion_sat import CatMotivocancelacionSat
from domain.utils.data_sanitization_utils import deep_type_to_string
from domain.utils.constants import ErrorCode
from domain.entities.companies.company import Company


class CFDIRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def cfdi_add_relationship(self, data: CfdisRelationship):
        data.date = pendulum.now(tz=TZ)
        self.session_manager.session.add(data)

    def cfdi_delete_relationship(self, document_id):
        query = select(CfdisRelationship).where(
            CfdisRelationship.document_id == document_id
        )
        cfdi_relationships = self.session_manager.session.exec(query).all()

        for cfdi_relationship in cfdi_relationships:
            self.session_manager.session.delete(cfdi_relationship)

    def change_status(self, entity, document_id, new_status):
        current_document = self.session_manager.session.get(entity, document_id)
        current_document.object_status_id = new_status

    def get_cfdi_related_documents(self, data, entity):
        current_document = self.session_manager.session.get(entity, data.get("cfdi_id"))
        query = select(CfdisRelationship).where(CfdisRelationship.document_id == data.get("cfdi_id"))
        new_uuid = []
        
        is_cancellation = False
        for cfdi_relationship in self.session_manager.session.exec(query).all():
            new_uuid.append(deep_type_to_string(cfdi_relationship.related_document_id))
            if(cfdi_relationship.is_cancellation): 
                is_cancellation = True
        
        if(not is_cancellation): 
            return None

        query = select(
            Company.issuing_company_id
        ).where(
            Company.company_id == current_document.company_id
        )
        issuing_company_id = self.session_manager.session.exec(query).first()
        
        return {
            "company_id": current_document.company_id,
            "new_uuid_sat": new_uuid,
        }

    def cancel_document(self, data, context, entity, state_value):
        """
        Cancela documentos según el tipo de cancelación.
        """
        cancellation_type = data.get("cancellation_type", "")
        
        if cancellation_type:  # Cancelación por sustitución
            return self._process_substitution_cancellation(data, context, entity, state_value)
        else:  # Solicitud de cancelación regular
            return self._process_regular_cancellation(data, context, entity, state_value)

    def _process_substitution_cancellation(self, data, context, entity, state_value):
        """Procesa cancelación por sustitución."""
        res_data = []
        new_uuid_sat = data.get("interfactura_cancellation_data", {}).get("new_uuid_sat")
        
        if not new_uuid_sat:
            return res_data
        
        for document_id_cancel in new_uuid_sat:
            document_data = self._cancel_single_document(
                document_id_cancel, data, context, entity, state_value
            )
            if document_data:
                document_data["new_uuid_sat_cancel"] = document_id_cancel
                res_data.append(document_data)
        
        return res_data

    def _process_regular_cancellation(self, data, context, entity, state_value):
        """Procesa solicitud de cancelación regular."""
        res_data = []
        document_uuid = data.get("general_cancellation_data", {}).get("document_uuid")
        
        if not document_uuid:
            return res_data
        
        document_data = self._cancel_single_document(
            document_uuid, data, context, entity, state_value, is_regular=True
        )
        if document_data:
            res_data.append(document_data)
        
        return res_data

    def _cancel_single_document(self, document_id, data, context, entity, state_value, is_regular=False):
        """Cancela un documento individual y retorna sus datos."""
        electronic_postmark = self._get_electronic_postmark(document_id, is_regular)
        current_document = self.session_manager.session.get(entity, document_id)
        
        if not current_document:
            return None
        
        # Actualizar documento con datos de cancelación
        self._update_document_cancellation_data(current_document, data, context, state_value)
        
        # Obtener motivo de cancelación
        cat_motivo_cancelacion = self._get_cancellation_reason(data)
        
        return {
            "uuid_postmark": electronic_postmark if electronic_postmark else 0,
            "company_id": current_document.company_id,
            "cat_motivo_cancelacion": cat_motivo_cancelacion.motivocancelacion_sat if cat_motivo_cancelacion else ""
        }

    def _get_electronic_postmark(self, document_id, is_regular=False):
        """Obtiene el sello electrónico del documento."""
        if is_regular:
            # Para cancelación regular, verificar que uuid_postmark no sea None
            query = select(ElectronicPostmark.uuid_postmark).where(
                (ElectronicPostmark.cfdi_id == document_id) &
                (ElectronicPostmark.uuid_postmark.is_not(None))
            )
        else:
            # Para sustitución
            query = select(ElectronicPostmark.uuid_postmark).where(
                ElectronicPostmark.cfdi_id == document_id
            )
        
        return self.session_manager.session.exec(query).first()

    def _update_document_cancellation_data(self, document, data, context, state_value):
        """Actualiza los datos de cancelación del documento."""
        interfactura_data = data.get("interfactura_cancellation_data", {})
        
        document.object_status_id = state_value
        document.cat_motivocancelacion_sat_id = interfactura_data.get("cancellation_reason_uuid")
        document.cancellation_user = context.get("email", "")
        document.cancellation_reason = interfactura_data.get("cancellation_comments", "")

    def _get_cancellation_reason(self, data):
        """Obtiene el motivo de cancelación desde la base de datos."""
        cancellation_reason_uuid = data.get("interfactura_cancellation_data", {}).get("cancellation_reason_uuid")
        
        if not cancellation_reason_uuid:
            return None
        
        query = select(CatMotivocancelacionSat).where(
            CatMotivocancelacionSat.cat_motivocancelacion_sat_id == cancellation_reason_uuid
        )
        
        try:
            return self.session_manager.session.exec(query).one()
        except Exception:
            return None