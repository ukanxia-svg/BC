from venv import logger
from domain.repositories.catalogs.cat_critical_exception_app import CatCriticalExceptionAppRepository
from infrastructure.session_manager import SessionManager
from result import Ok, Err
from application.actions.custom_action import register_action
from domain.entities.filter import FilterBilling

@register_action("billing-collect.critical-exception-app.search.in")
def search_critical_exception_app_action(_filterBilling, context):
    name_filter = _filterBilling.get("name", "").strip()

    logger.info(f"Buscando por name: '{name_filter}'")

    with SessionManager() as session_manager:
        critical_exception_app_repo = CatCriticalExceptionAppRepository(session_manager)
        search_results = critical_exception_app_repo.get_cat_critical_exception_app_by_id(name_filter)

        logger.info(f"Resultados encontrados: {len(search_results)}")
        return Ok(search_results)
