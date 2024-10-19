from application.actions.custom_action import register_action
from sqlalchemy.exc import IntegrityError
import logging
from domain.repositories.catalogs.catalogs_repository import CatalogsRepository
from domain.utils.constants import ErrorCode
from infrastructure.session_manager import SessionManager
from infrastructure.session_transaction import session_transaction
from result import Ok, Err

logger = logging.getLogger(__name__)


@register_action("billing-collect.get-classification-catalogs.list.in")
@session_transaction
def get_classification_catalogs(data, context):
    try:
        with SessionManager() as session_manager:
            repository = CatalogsRepository(session_manager)
            return Ok(repository.listClassificationCatalogs(data))

    except IntegrityError as e:
        logger.error(
            f"Error de integridad de datos: {e}", stack_info=True, exc_info=True
        )
        return Err(ErrorCode.ERROR_INTEGRITY.value)

