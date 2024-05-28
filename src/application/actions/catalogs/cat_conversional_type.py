

from application.actions.custom_action import register_action
from domain.repositories.catalogs.cat_conversion_type_repository import Conversion_Type_Repository
from infrastructure.session_transaction import session_transaction


from result import Ok
from application.actions.custom_action import register_action
from domain.entities.filter import FilterContract, FilterConversionType
from domain.repositories.Contract.contract import ContractRepository
from domain.utils.data_sanitization_utils import deep_type_to_string
from infrastructure.session_manager import SessionManager

@register_action("billing-collect.conversion-type-by-id.search.in")
def search_conversion_type_by_Id_action(_filterContract, context):

    filters = FilterConversionType(**_filterContract)

    with SessionManager() as session_manager:
        contract_repo = Conversion_Type_Repository(session_manager)
        search_results = contract_repo.search_conversion_type(filters)

        return Ok(deep_type_to_string(search_results))