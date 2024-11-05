from result import Err, Ok
from application.actions.custom_action import register_action
from domain.repositories.catalogs.cat_usocfdi_filter_tax_regime import (
    Cat_usocfdi_filter_tax_regime_repository,
)
from infrastructure.session_manager import SessionManager


@register_action("billing-collect.usocfdi-filter-tax-regime.list.in")
def exponer_catalogo(data, context):
    tax_regime_id = data.get("cat_regimenfiscal_sat_id")
    if not tax_regime_id:
        return Ok([])

    with SessionManager() as session_manager:
        usocfdi_filter_tax_regime_repository = Cat_usocfdi_filter_tax_regime_repository(
            session_manager
        )
        formatted_result = usocfdi_filter_tax_regime_repository.get_usocfdi_filter_tax_regime_repository(
            tax_regime_id
        )
        if formatted_result:
            formatted_result = [entity.to_dict() for entity in formatted_result]
            return Ok(formatted_result or [])
