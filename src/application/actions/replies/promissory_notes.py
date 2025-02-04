from decimal import Decimal
import logging
import pendulum
from result import Err, Ok
from application.actions.custom_action import register_action
from domain.repositories.promissory_note.promissorynotes_repository import PromissoryNoteRepository
from domain.utils.constants import TZ
from infrastructure.session_manager import SessionManager
from domain.entities.promissory_note.promissory_notes import PromissoryNote as PromissoryNoteEntity
from domain.utils.status_enums import PromissoryNote
from uuid import UUID

logger = logging.getLogger(__name__)

@register_action("negotiation.promissory-notes-integration.created")
def promissory_note_replica_create(data, context):
    try:
        promissory_note = data["promissory_notes_integration"]
        if "promissory_note_integration_id" in promissory_note:
            promissory_note["promissory_note_id"] = promissory_note.pop("promissory_note_integration_id")
        
        if "contract_integration_id" in promissory_note:
            promissory_note["contract_id"] = promissory_note.pop("contract_integration_id")

        creation_date = promissory_note.get("created_at", pendulum.now(tz=TZ))
        usuario = promissory_note.get("created_by", context["email"])
        promissory_note["created_at"] = creation_date
        promissory_note["created_by"] = usuario

        with SessionManager() as session_manager:
            data_promissory_note = PromissoryNoteEntity(**promissory_note)
            promissory_note_repo = PromissoryNoteRepository(session_manager)
            promissory_note_repo.promissory_note_add(data_promissory_note)

            response = 'Promissory note created successfully'
            logger.info(f"request_id: {context['request_id']} - sending response: SUCCESS: {response}")
            return Ok(response)
    except Exception as e:
        logger.error(f"request_id: {context['request_id']} - sending response {e}")
        return Err(f"Error creating promissory note: {e}")

@register_action("negotiation.promissory-notes-clone-integration.created")
def promissory_note_integration_replica_create(data, context):
    try:
        promissory_note = data["promissory_notes_integration"]
        if "promissory_note_integration_id" in promissory_note:
            promissory_note["promissory_note_id"] = promissory_note.pop("promissory_note_integration_id")
        
        if "contract_integration_id" in promissory_note:
            promissory_note["contract_id"] = promissory_note.pop("contract_integration_id")

        creation_date = promissory_note.get("created_at", pendulum.now(tz=TZ))
        usuario = promissory_note.get("created_by", context["email"])
        promissory_note["created_at"] = creation_date
        promissory_note["created_by"] = usuario

        with SessionManager() as session_manager:
            data_promissory_note = PromissoryNoteEntity(**promissory_note)
            promissory_note_repo = PromissoryNoteRepository(session_manager)
            promissory_note_repo.promissory_note_add(data_promissory_note)

            response = 'Promissory note created successfully'
            logger.info(f"request_id: {context['request_id']} - sending response: SUCCESS: {response}")
            return Ok(response)
    except Exception as e:
        logger.error(f"request_id: {context['request_id']} - sending response {e}")
        return Err(f"Error creating promissory note: {e}")

@register_action("negotiation.promissory-notes-integration.updated")
def promissory_note_replica_update(data, context):
    try:
        promissory_note = data["promissory_notes_integration"]
        if "promissory_note_integration_id" in promissory_note:
            promissory_note["promissory_note_id"] = promissory_note.pop("promissory_note_integration_id")
        
        if "contract_integration_id" in promissory_note:
            promissory_note["contract_id"] = promissory_note.pop("contract_integration_id")
        
        update_date = promissory_note.get("updated_at", pendulum.now(tz=TZ))
        usuario = promissory_note.get("updated_by", context["email"])
        promissory_note["updated_at"] = update_date
        promissory_note["updated_by"] = usuario
        data_promissory_note = PromissoryNoteEntity(**promissory_note)

        with SessionManager() as session_manager:
            promissory_note_repo = PromissoryNoteRepository(session_manager)
            promissory_note_repo.promissory_note_integration_update(data_promissory_note)

            response = 'Promissory note updated successfully'
            logger.info(f"request_id: {context['request_id']} - sending response: SUCCESS: {response}")
            return Ok(response)
    except Exception as e:
        logger.error(f"request_id: {context['request_id']} - sending response {e}")
        return Err(f"Error updating promissory note: {e}")

@register_action("negotiation.promissory-notes-clone-integration.updated")
def promissory_note_integration_replica_update(data, context):
    try:
        promissory_note = data["promissory_notes_integration"]
        if "promissory_note_integration_id" in promissory_note:
            promissory_note["promissory_note_id"] = promissory_note.pop("promissory_note_integration_id")
        
        if "contract_integration_id" in promissory_note:
            promissory_note["contract_id"] = promissory_note.pop("contract_integration_id")
        
        update_date = promissory_note.get("updated_at", pendulum.now(tz=TZ))
        usuario = promissory_note.get("updated_by", context["email"])
        promissory_note["updated_at"] = update_date
        promissory_note["updated_by"] = usuario
        data_promissory_note = PromissoryNoteEntity(**promissory_note)

        with SessionManager() as session_manager:
            promissory_note_repo = PromissoryNoteRepository(session_manager)
            promissory_note_repo.promissory_note_integration_update(data_promissory_note)

            response = 'Promissory note updated successfully'
            logger.info(f"request_id: {context['request_id']} - sending response: SUCCESS: {response}")
            return Ok(response)
    except Exception as e:
        logger.error(f"request_id: {context['request_id']} - sending response {e}")
        return Err(f"Error updating promissory note: {e}")
    
@register_action("negotiation.promissory-notes-integration.disabled")
def promissory_note_replica_delete(data, context):
    try:
        with SessionManager() as session_manager:
            promissory_note_id = data["promissory_notes_integration"]["promissory_note_integration_id"]
            promissory_note_id = UUID(promissory_note_id)
            usuario = context["email"]
            disable_time = pendulum.now(tz=TZ)
            promissory_note_repo = PromissoryNoteRepository(session_manager)
            current_data = promissory_note_repo.get_promissory_note_by_id(promissory_note_id)
            promissory_note_checks = {}
            promissory_note_checks["Existencia en DS"] = current_data is not None
            if not promissory_note_checks["Existencia en DS"]:
                response = f"No se puede desactivar el pagare. No existe en DS"
                raise Exception(response)
            logger.info(f"request_id: {context['request_id']} - Pagare encontrado: {current_data}")
            promissory_note_checks["El estatus debe ser PENDIENTE"] = str(current_data.object_status_id) == PromissoryNote.PENDIENTE.value
            promissory_note_checks["No debe estar saldado"] = current_data.settled == Decimal('0')
            promissory_note_checks["No debe haber monto aplicado"] =  current_data.applied_amount == Decimal('0')

            if all(promissory_note_checks.values()):
                current_data.object_status_id = PromissoryNote.ELIMINADO.value
                current_data.updated_at = disable_time
                current_data.updated_by = usuario
                promissory_note_repo.promissory_note_integration_update(current_data)
                response = 'Promissory note disabled'
                logger.info(f"request_id: {context['request_id']} - sending response: SUCCESS: {response}")
                return Ok(response)
            else:
                failed_checks = [key for key, value in promissory_note_checks.items() if not value]
                response = f"No se puede desactivar el pagare. Fallos: {', '.join(failed_checks)}"
                raise Exception(response)
    except Exception as e:
        logger.error(f"request_id: {context['request_id']} - sending response: Error in PromissoryNotes: {e}")
        return Err(f"Error in PromissoryNotes: {e}")
