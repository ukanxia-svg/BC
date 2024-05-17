from result import Ok
from application.actions.custom_action import register_action
from domain.entities.filter import FilterContract
from domain.repositories.Contract.contract import ContractRepository
from infrastructure.session_manager import SessionManager

@register_action("billing-collect.contract-by-id.search.in")
def search_contract_by_Id_action(_filterContract, context):

    filters = FilterContract(**_filterContract)

    with SessionManager() as session_manager:
        contract_repo = ContractRepository(session_manager)
        search_results = contract_repo.search_contract(filters)

        return Ok(search_results)