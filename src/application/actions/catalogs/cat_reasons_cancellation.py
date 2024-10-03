from result import Ok
from application.actions.custom_action import register_action
from domain.repositories.catalogs.cat_reasons_cancellation import CatReasonsCancellationRepository
from domain.utils.replace_to_str import replace_to_str
from infrastructure.session_manager import SessionManager
from domain.entities.filter import FilterSubjects
from domain.utils.data_sanitization_utils import deep_type_to_string

@register_action("billing-collect.cat-reasons-cancellation.get.in")
def get_reasons_cancellation_by_subsidiary(data, context):

    with SessionManager() as session_manager:
        reasons_cancellation_repository = CatReasonsCancellationRepository(session_manager)
        filter = FilterSubjects(**data)

        results = reasons_cancellation_repository.get_cancellation_reasons(filter)

        return Ok(deep_type_to_string(results))