from typing import Optional
from result import Ok
from application.actions.custom_action import register_action
from domain.entities.catalogs.business_areas import BusinessAreas
from domain.repositories.business_areas.business_areas_repository import BusinessAreasRepository
from domain.utils.constants import ErrorCode
from infrastructure.session_manager import SessionManager
from domain.entities.filter import FilterBusinessAreas
from uuid_extensions import uuid7

@register_action("billing-collect.business-areas.search.in")
def get_business_areas(data, context):

    with SessionManager() as session_manager:

        data['search_text'] =  'fi'.upper()
        filters = FilterBusinessAreas(**data)
        business_areas_repository = BusinessAreasRepository(BusinessAreas, session_manager)

        try:
            result = business_areas_repository.get_business_area(filters)
            return Ok(result)
        except Exception as e:
            raise Exception(f"{ErrorCode.INTERNAL_ERROR.value}")