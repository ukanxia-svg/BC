import logging
import pendulum
from result import Err, Ok
from application.actions.custom_action import register_action
from domain.repositories.promissory_note.promissorynotes_repository import PromissoryNoteRepository
from domain.utils.constants import TZ
from infrastructure.session_manager import SessionManager
from domain.entities.promissory_note.promissory_notes import PromissoryNote as PromissoryNoteEntity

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