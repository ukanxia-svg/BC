import logging
from sqlalchemy.exc import IntegrityError
from domain.utils.constants import ErrorCode

from result import Ok, Err
from application.actions.custom_action import register_action
from domain.entities.filter import FilterContract
from domain.repositories.Contract.contract import ContractRepository
from domain.repositories.Contract.filtered_contract_repository import FilteredContractRepository
from domain.repositories.Contract.contracts_invoice_repository import ContractsInvoiceRepository
from domain.utils.data_sanitization_utils import deep_type_to_string
from infrastructure.session_manager import SessionManager
from domain.entities.contracts.contracts import Contract
from domain.entities.contracts.contracts_invoice import ContractsInvoice
from domain.entities.filter import FilterContractsByCompanyClientYear

logger = logging.getLogger(__name__)

@register_action("billing-collect.contract-by-id.search.in")
def search_contract_by_Id_action(_filterContract, context): 

    filters = FilterContract(**_filterContract)

    with SessionManager() as session_manager:
        contract_repo = ContractRepository(session_manager)
        search_results = contract_repo.search_contract(filters) 

        return Ok(deep_type_to_string(search_results))


@register_action("billing-collect.contracts-balance.search.in")
def search_contract_and_balance_get_list_action(_filterContract, context):

    filters = FilterContract(**_filterContract)

    with SessionManager() as session_manager:
        contract_repo = ContractRepository(session_manager)

        search_results = contract_repo.search_contracts_and_balance(filters)

        return Ok(deep_type_to_string(search_results))

    
    
@register_action("billing-collect.filtered-contracts-by-company-client-year.list.in")
def filtered_contracts_by_company_client_year(data, context):
    logger.debug(f"Data: {data} ")
    try:
        with SessionManager() as session_manager:
            repository = FilteredContractRepository(Contract, session_manager)
            filter = FilterContractsByCompanyClientYear(**data)  
            results = repository.filtered_contracts_by_company_client_year(filter)
            return Ok(results)
        
    except IntegrityError as e:
        logger.error(f"Data integrity error: {e}", stack_info=True, exc_info=True)
        return Err(ErrorCode.ERROR_INTEGRITY.value)
    

@register_action("billing-collect.contracts-invoice-by-invoice-id.list.in")
def get_contracts_invoice_by_invoice_id(data,context):
    with SessionManager() as session_manager:
        contracts_invoice_repository = ContractsInvoiceRepository(ContractsInvoice, session_manager)
        invoices = contracts_invoice_repository.get_contracts_invoices()
        return Ok(invoices)

