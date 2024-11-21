
import pendulum
from result import Err, Ok
from application.actions.custom_action import register_action
from domain.entities.companies.products import Products
from domain.repositories.companies.product import ProductsRepository
from domain.utils.constants import TZ
from infrastructure.session_manager import SessionManager


@register_action("system.product.created")
def create_product(information, context):
    try:
        with SessionManager() as session_manager:
            usuario = context["email"]
            product = information["product"]

            data_product = Products(**product)
            data_product.created_by = usuario
            data_product.created_at = pendulum.now(tz=TZ)
            product_repository = ProductsRepository(Products, session_manager)
            product_repository.product_add(data_product)

            return Ok("Product created successfully")
    except Exception as e:
        return Err(f"Error: No se completo la replica del producto\n {str(e)}")
    
@register_action("system.product.updated")
def update_product(information, context):
    try:
        with SessionManager() as session_manager:
            usuario = context["email"]
            product = information["product"]
            
            data_product = Products(**product)
            data_product.updated_by = usuario
            data_product.updated_at = pendulum.now(tz=TZ)
            product_repository = ProductsRepository(Products, session_manager)
            product_repository.product_update(data_product)

            return Ok("Product updated successfully")
    except Exception as e:
        return Err(f"Error: No se completo la replica del producto\n {str(e)}")