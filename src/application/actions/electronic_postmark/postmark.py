from venv import logger
from application.actions.custom_action import register_action
from application.events_manager import DOMAIN_EVENTS
from domain.repositories.electronic_postmark.electronic_postmark import ElectronicPostmarkRepository
from domain.utils.constants import ErrorCode
from infrastructure.session_manager import SessionManager
from domain.entities.invoice.electronic_postmark import ElectronicPostmark
from result import Ok, Err

from domain.utils.replace_to_str import replace_to_str

@register_action("ds-multipac.electronic-document.answer.out")
def update_electronic_postmark(data, context):
    try:
        with SessionManager() as session_manager:
            if(data.get("document_name") and data.get("uuid_postmark") and
            data.get("postmark_date") and data.get("folio")):
                electronic_postmark_repository = ElectronicPostmarkRepository(session_manager)
                electronic_postmark_repository.electronic_postmark_update(
                    ElectronicPostmark(**{
                        "document_name": data.get("document_name"),
                        "uuid_postmark": data.get("uuid_postmark"),
                        "postmark_date": data.get("postmark_date"),
                        "send_date": data.get("send_date"),
                        "last_answer_date": data.get("last_answer_date"),
                        "postmark": data.get("postmark"),
                        "error": data.get("error")                    
                    }),
                    data.get("folio"),
                context.get("email")
                )
                DOMAIN_EVENTS["ds-multipac.electronic-document.answer.out"][0]["data"] = data
                return Ok("Postmark updated successfully")
            else:
                return Err(ErrorCode.MISSING_ARGUMENTS.value)
    except Exception as e:
        logger.error(f" Error: {e}, event: ds-multipac.electronic-document.answer.out")
        return Err(ErrorCode.INTERNAL_ERROR.value)
        