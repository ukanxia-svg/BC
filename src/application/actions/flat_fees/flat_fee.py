from result import Err, Ok
from application.actions.custom_action import register_action
from domain.entities.filter import FilterBilling
from domain.entities.invoice.invoices import Invoices
from domain.repositories.flat_fees.flat_fee import FlatFeeRepository
from domain.utils.constants import ErrorCode
from domain.utils.replace_to_str import replace_to_str
from infrastructure.session_manager import SessionManager

@register_action("billing-collect.flat-fee.get.in")
def get_flat_fees(data, context):
    with SessionManager() as session_manager:
        flat_fee_repository = FlatFeeRepository(Invoices, session_manager)

        if(not(
            data.get("date_init") and 
            data.get("date_end") and
            data.get("customer_id") and
            data.get("company_id")
        )):
            return Err(ErrorCode.MISSING_ARGUMENTS.value)
        
        results = flat_fee_repository.get_flat_fees(FilterBilling(**data))
        formatted_results = [
               replace_to_str(
                   {column: getattr(result, column) for column in result._fields}
               )
               for result in results
           ]
        
        return Ok(formatted_results)