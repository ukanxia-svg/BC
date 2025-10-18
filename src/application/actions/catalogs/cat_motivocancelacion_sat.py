from result import Ok
from application.actions.custom_action import register_action
from domain.repositories.catalogs.cat_motivocancelacion_sat_repository import CatMotivoCancelacionSatRepository
from domain.utils.replace_to_str import replace_to_str
from infrastructure.session_manager import SessionManager

@register_action("billing-collect.cat-motivocancelacion-sat.get.in")
def get_motivos_cancelacion_sat(data, context):

    with SessionManager() as session_manager:
        motivo_cancelacion_repository = CatMotivoCancelacionSatRepository(session_manager)

        results = motivo_cancelacion_repository.get_motivos_cancelacion_sat(data)
        formatted_results = [replace_to_str(result.model_dump()) for result in results]

        return Ok(formatted_results)