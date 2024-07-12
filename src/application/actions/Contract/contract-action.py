from result import Ok
from application.actions.custom_action import register_action
from domain.entities.filter import FilterContract
from domain.repositories.Contract.contract import ContractRepository
from domain.utils.data_sanitization_utils import deep_type_to_string
from infrastructure.session_manager import SessionManager
    

@register_action("billing-collect.contract-by-id.search.in")
def search_contract_by_Id_action(_filterContract, context): 

    filters = FilterContract(**_filterContract)

    with SessionManager() as session_manager:
        contract_repo = ContractRepository(session_manager)
        search_results = contract_repo.search_contract(filters) 

        return Ok(deep_type_to_string(search_results))


@register_action("billing-collect.contracts-balance.search.in")
def search_contract_by_customer_and_company_action(_filterContract, context):

    filters = FilterContract(**_filterContract)

    with SessionManager() as session_manager:
        contract_repo = ContractRepository(session_manager)
        search_results = contract_repo.search_contract_by_customer_and_company(filters)

        return Ok(deep_type_to_string(search_results))
