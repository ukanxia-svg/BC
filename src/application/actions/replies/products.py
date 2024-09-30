import pendulum
from result import Err, Ok
from application.actions.custom_action import register_action
from domain.entities.companies.products import Products
from domain.repositories.companies.product import ProductsRepository
from domain.utils.constants import TZ
from infrastructure.session_manager import SessionManager

@register_action("system.product.created")
def create_products(information, context):
    try:
        with SessionManager() as session_manager:
            user = context["email"]
            products = information
            data_products = Products(**products)
            data_products.created_by = user
            data_products.created_at = pendulum.now(tz=TZ)
            repository = ProductsRepository(Products, session_manager)
            repository.product_add(data_products)                      
            return Ok("Product created successfully")
    except Exception as e:
        return Err(f"Error: no se ha completado la replica de datos\n {str(e)}")
    
@register_action("system.product.updated")
def update_products(information, context):
    try:
        with SessionManager() as session_manager:
            user = context["email"]
            products = information
            data_products = Products(**products)
            data_products.updated_by = user
            data_products.updated_at = pendulum.now(tz=TZ)
            repository = ProductsRepository(Products, session_manager)
            repository.product_update(data_products)                      
            return Ok("Product updated successfully")
    except Exception as e:
        return Err(f"Error: no se ha completado la replica de datos\n {str(e)}")