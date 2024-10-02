import pendulum
from result import Err, Ok
from application.actions.custom_action import register_action
from domain.entities.catalogs.business_areas import *
from domain.repositories.business_areas.business_areas_repository import *
from domain.utils.constants import TZ
from infrastructure.session_manager import SessionManager

@register_action("system.business-areas-types.created")
def create_business_areas_types(information, context):
    try:
        with SessionManager() as session_manager:
            user = context["email"]
            data_entity = information
            data_cat_business_areas_types = CatBusinessAreasTypes(**data_entity)
            data_cat_business_areas_types.created_by = user
            data_cat_business_areas_types.created_at = pendulum.now(tz=TZ)
            repository = BusinessAreasRepository(CatBusinessAreasTypes, session_manager)
            repository.cat_business_areas_types_add(data_cat_business_areas_types)                      
            return Ok("cat_business_areas_types created successfully")
    except Exception as e:
        return Err(f"Error: no se ha completado la replica de datos\n {str(e)}")
    
@register_action("system.business-areas-types.updated")
def update_business_areas_types(information, context):
    try:
        with SessionManager() as session_manager:
            user = context["email"]
            data_entity = information
            data_cat_business_areas_types = CatBusinessAreasTypes(**data_entity)
            data_cat_business_areas_types.updated_by = user
            data_cat_business_areas_types.updated_at = pendulum.now(tz=TZ)
            repository = BusinessAreasRepository(CatBusinessAreasTypes, session_manager)
            repository.cat_business_areas_types_update(data_cat_business_areas_types)                      
            return Ok("cat_business_areas_types updated successfully")
    except Exception as e:
        return Err(f"Error: no se ha completado la replica de datos\n {str(e)}")

@register_action("system.business-areas.created")
def create_business_areas(information, context):
    try:
        with SessionManager() as session_manager:
            user = context["email"]
            data_entity = information
            data_business_areas = BusinessAreas(**data_entity)
            data_business_areas.created_by = user
            data_business_areas.created_at = pendulum.now(tz=TZ)
            repository = BusinessAreasRepository(BusinessAreas, session_manager)
            repository.business_areas_add(data_business_areas)                      
            return Ok("business_areas created successfully")
    except Exception as e:
        return Err(f"Error: no se ha completado la replica de datos\n {str(e)}")

@register_action("system.business-areas.updated")
def update_business_areas(information, context):
    try:
        with SessionManager() as session_manager:
            user = context["email"]
            data_entity = information
            data_business_areas = BusinessAreas(**data_entity)
            data_business_areas.updated_by = user
            data_business_areas.updated_at = pendulum.now(tz=TZ)
            repository = BusinessAreasRepository(BusinessAreas, session_manager)
            repository.business_areas_update(data_business_areas)                      
            return Ok("business_areas updated successfully")
    except Exception as e:
        return Err(f"Error: no se ha completado la replica de datos\n {str(e)}")

@register_action("system.business-areas-products.created")
def create_business_areas_products(information, context):
    try:
        with SessionManager() as session_manager:
            user = context["email"]
            data_entity = information
            class_data = BusinessAreaProductsFilter(**data_entity)
            repository = BusinessAreasRepository(BusinessAreasProducts, session_manager)

            for BusinessAreas_Product in class_data.BusinessAreas_products_ids:
                _BusinessAreas_Products = BusinessAreasProducts()
                _BusinessAreas_Products.business_area_product_id = BusinessAreas_Product.business_area_product_id
                _BusinessAreas_Products.business_area_id = class_data.BusinessAreas_products.business_area_id
                _BusinessAreas_Products.product_id = BusinessAreas_Product.product_id
                _BusinessAreas_Products.object_status_id = class_data.BusinessAreas_products.object_status_id
                _BusinessAreas_Products.created_by = user
                _BusinessAreas_Products.created_at=pendulum.now(tz=TZ)
                repository.business_areas_products_create(_BusinessAreas_Products)

            return Ok("business_areas_products created successfully")
    except Exception as e:
        return Err(f"Error: no se ha completado la replica de datos\n {str(e)}")
    
@register_action("system.business-areas-products.updated")
def update_business_areas_products(information, context):
    try:
        with SessionManager() as session_manager:
            user = context["email"]
            data_entity = information
            data_business_areas_products = BusinessAreasProducts(**data_entity)
            repository = BusinessAreasRepository(BusinessAreasProducts, session_manager)

            data_business_areas_products.updated_by = user
            data_business_areas_products.updated_at= pendulum.now(tz=TZ)
            repository.business_areas_products_update(data_business_areas_products)

            return Ok("business_areas_products updated successfully")
    except Exception as e:
        return Err(f"Error: no se ha completado la replica de datos\n {str(e)}")

@register_action("system.business_line.created")
def create_business_line(information, context):
    try:
        with SessionManager() as session_manager:
            user = context["email"]
            data = information

            cat_business_line = CatBusinessLine(**data)
            cat_business_line.created_by = user
            cat_business_line.created_at = pendulum.now(tz=TZ)

            cat_object_repository = BusinessAreasRepository(CatBusinessLine, session_manager)
            cat_object_repository.cat_business_line_add(cat_business_line)

            return Ok("Cat_Business_Line created successfully")
    except Exception as e:
        return Err(f"Error: no se ha completado la replica de datos\n {str(e)}")

@register_action("system.business_line.updated")
def update_business_line(information, context):
    try:
        with SessionManager() as session_manager:
            user = context["email"]
            data = information

            cat_business_line = CatBusinessLine(**data)

            cat_business_line.updated_by = user
            cat_business_line.updated_at = pendulum.now(tz=TZ)

            cat_object_repository = BusinessAreasRepository(CatBusinessLine, session_manager)
            cat_object_repository.cat_business_line_update(cat_business_line)
            return Ok("Cat_Business_Line updated successfully")
    except Exception as e:
        return Err(f"Error: no se ha completado la replica de datos\n {str(e)}")
    