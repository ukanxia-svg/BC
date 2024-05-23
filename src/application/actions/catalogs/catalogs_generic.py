from application.actions.custom_action import register_action
from domain.repositories.catalogs.catalogs_repository import CatalogsRepository
from infrastructure.session_manager import SessionManager
from infrastructure.session_transaction import session_transaction
from result import Ok, Err


@register_action("billing-collect.catalog.list.all.in")
@session_transaction
def get_payment_list_example(data, context):
    try:
        with SessionManager() as session_manager:
            repository = CatalogsRepository(session_manager)
            return Ok(repository.listCatalogs(data))

    except Exception as e:
        return Err(f"Unexpected error: {str(e)}")
