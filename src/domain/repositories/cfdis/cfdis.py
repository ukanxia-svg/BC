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
            self.session_manager.session.commit()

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
            if(cfdi_relationship.is_cancellation): is_cancellation = True
        
        if(not is_cancellation): return None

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
        #sustitución
        res_data = [] 
        if data.get("cancellation_type"):
            if data.get("interfactura_cancellation_data").get("new_uuid_sat"):
                documents_id = data.get("interfactura_cancellation_data").get("new_uuid_sat")

                for document_id_cancel in documents_id:
                    query = select(ElectronicPostmark.uuid_postmark).where(ElectronicPostmark.cfdi_id == document_id_cancel)
                    electronic_postmark = self.session_manager.session.exec(query).first()

                    current_document = self.session_manager.session.get(entity, document_id_cancel)

                    current_document.object_status_id = state_value
                    current_document.cat_motivocancelacion_sat_id = data.get("interfactura_cancellation_data").get("cancellation_reason_uuid")
                    current_document.cancellation_user = context["email"]
                    current_document.date_cancel = pendulum.now(tz=TZ)
                    current_document.cancellation_reason = data.get("interfactura_cancellation_data").get("cancellation_comments","")

                    query = select(CatMotivocancelacionSat).where(
                        CatMotivocancelacionSat.cat_motivocancelacion_sat_id == data["interfactura_cancellation_data"]["cancellation_reason_uuid"]
                    )
                    cat_motivo_cancelacion = self.session_manager.session.exec(query).one()
                    res_data.append({
                        "uuid_postmark": electronic_postmark,
                        "company_id": current_document.company_id,
                        "cat_motivo_cancelacion": cat_motivo_cancelacion.motivocancelacion_sat,
                        "new_uuid_sat_cancel" : document_id_cancel
                    })

            return res_data
        else:
            #solicitud de cancelación
            if data.get("cancellation_type","") == "":
                if data.get("general_cancellation_data").get("document_uuid"):

                    document_id_to_cancell = data.get("general_cancellation_data").get("document_uuid")
                    query = select(ElectronicPostmark.uuid_postmark).where((ElectronicPostmark.cfdi_id == document_id_to_cancell) &(ElectronicPostmark.uuid_postmark.is_not(None)))
                    print("solicitud de cancelacion")
                    print(query)
                    electronic_postmark = self.session_manager.session.exec(query).first()
                    current_document = self.session_manager.session.get(entity, document_id_to_cancell)
                    query_mot = select(CatMotivocancelacionSat).where(CatMotivocancelacionSat.cat_motivocancelacion_sat_id == data["interfactura_cancellation_data"]["cancellation_reason_uuid"])
                    cat_motivo_cancelacion = self.session_manager.session.exec(query_mot).one()

                    current_document.object_status_id = state_value
                    current_document.cat_motivocancelacion_sat_id = data.get("interfactura_cancellation_data").get("cancellation_reason_uuid")
                    current_document.cancellation_user = context["email"]
                    current_document.date_cancel = pendulum.now(tz=TZ)
                    res_data.append({
                        "uuid_postmark": electronic_postmark if electronic_postmark else 0,
                        "company_id": current_document.company_id,
                        "cat_motivo_cancelacion": cat_motivo_cancelacion.motivocancelacion_sat
                    })
            return res_data
                  

    
        # else:
        #     document_id = data.get("general_cancellation_data").get("document_uuid")

        #     query = select(ElectronicPostmark.uuid_postmark).where(ElectronicPostmark.cfdi_id == document_id)
        #     electronic_postmark = self.session_manager.session.exec(query).first()

        #     current_document = self.session_manager.session.get(entity, data.get("general_cancellation_data").get("document_uuid"))

        #     current_document.object_status_id = state_value
        #     current_document.cat_motivocancelacion_sat_id = data.get("interfactura_cancellation_data").get("cancellation_reason_uuid")
        #     current_document.cancellation_user = context["email"]
        #     current_document.date_cancel = pendulum.now(tz=TZ)
        #     current_document.cancellation_reason = data.get("interfactura_cancellation_data").get("cancellation_comments")

        #     query = select(CatMotivocancelacionSat).where(
        #         CatMotivocancelacionSat.cat_motivocancelacion_sat_id
        #         == data["interfactura_cancellation_data"]["cancellation_reason_uuid"]
        #     )
        #     cat_motivo_cancelacion = self.session_manager.session.exec(query).one()

        #     return {
        #         "uuid_postmark": electronic_postmark,
        #         "company_id": current_document.company_id,
        #         "cat_motivo_cancelacion": cat_motivo_cancelacion.motivocancelacion_sat
        #     }
