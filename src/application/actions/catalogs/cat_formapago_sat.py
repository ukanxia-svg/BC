from domain.utils.replace_to_str import replace_to_str

from application.actions.custom_action import register_action
from infrastructure.session_transaction import session_transaction
from result import Ok, Err
from domain.entities.catalogs.cat_formapago_sat import CatFormaPagoSat
from domain.repositories.catalogs.cat_formapago_sat_repository import (
    CatFormapagoSatRepository,
)


@register_action("search_entity_cat_formapago_sat")
@session_transaction
def search_entity_cat_formapago_sat(data, context):
    try:
        session = context["session"]
        repository = CatFormapagoSatRepository(CatFormaPagoSat, session)
        search_query = data.get("data", {}).get("name", "")

        results = repository.search_formapago_sat(search_query)
        formatted_results = []

        for result in results:

            result_dict = {
                column: getattr(result, column, None) for column in result._fields
            }
            formatted_results.append(replace_to_str(result_dict))

        return Ok(formatted_results)
    except Exception as e:
        return Err(f"Unexpected error: {str(e)}")
