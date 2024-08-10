import pendulum
from result import Err, Ok
from application.actions.custom_action import register_action
from domain.entities.companies.company_product_subsidiary import CompanyProductSubsidiary
from domain.entities.companies.subsidiary import Subsidiaries
from domain.repositories.companies.subsidiary import SubsidiariesRepository
from domain.utils.constants import TZ
from infrastructure.session_manager import SessionManager


@register_action("system.subsidiary.created")
def create_subsidiary(information, context):
    try:
        with SessionManager() as session_manager:
            usuario = context["email"]
            data_subsidiary = Subsidiaries(**information)
            data_subsidiary.created_by = usuario
            data_subsidiary.created_at = pendulum.now(tz=TZ)
            repo_subsidiary = SubsidiariesRepository(Subsidiaries, session_manager)
            repo_subsidiary.subsidiary_add(data_subsidiary)

            return Ok("Subsidiary created successfully")
    except Exception as e:
        return Err(f"Error: No se completo la replica de la sucursal {str(e)}")

@register_action("system.subsidiary-with-products.created")
def create_subsidiary_with_producs(information, context):
    try:
        with SessionManager() as session_manager:
            usuario = context["email"]
            subsidiary = information["subsidiary"]
            data_subsidiary = Subsidiaries(**subsidiary)
            data_subsidiary.created_by = usuario
            data_subsidiary.created_at = pendulum.now(tz=TZ)
            repo_subsidiary = SubsidiariesRepository(Subsidiaries, session_manager)
            repo_subsidiary.subsidiary_add(data_subsidiary)

            products = information.get("products", [])
            for product in products:
                product = CompanyProductSubsidiary(**product)
                repo_subsidiary.subsiadiary_add_product(data_subsidiary, product)    

            return Ok("Subsidiary created successfully")
    except Exception as e:
        return Err(f"Error: No se completo la replica de la sucursal {str(e)}")

@register_action("system.subsidiary.updated")
def update_subsidiary(information, context):
    try:
        with SessionManager() as session_manager:
            usuario = context["email"]
            subsidiary = information["subsidiary"]
            data_subsidiary = Subsidiaries(**subsidiary)
            data_subsidiary.created_by = usuario
            data_subsidiary.created_at = pendulum.now(tz=TZ)
            repo_subsidiary = SubsidiariesRepository(Subsidiaries, session_manager)
            repo_subsidiary.subsidiary_update(data_subsidiary)

            return Ok("Subsidiary updated successfully")
    except Exception as e:
        return Err(f"Error: No se completo la replica de la sucursal {str(e)}")
    
@register_action("system.subsidiary-with-products.updated")
def update_subsidiary_with_producs(information, context):
    try:
        with SessionManager() as session_manager:
            usuario = context["email"]
            subsidiary = information["subsidiary"]
            data_subsidiary = Subsidiaries(**subsidiary)
            data_subsidiary.created_by = usuario
            data_subsidiary.created_at = pendulum.now(tz=TZ)
            repo_subsidiary = SubsidiariesRepository(Subsidiaries, session_manager)
            repo_subsidiary.subsidiary_update(data_subsidiary)

            subsidiary_products = information.get("products", [])
            data_subsidiary_products = [CompanyProductSubsidiary(**product) for product in subsidiary_products]
            repo_subsidiary.subsidiary_product_update(data_subsidiary.subsidiary_id, data_subsidiary_products)

            return Ok("Subsidiary updated successfully")
    except Exception as e:
        return Err(f"Error: No se completo la replica de la sucursal {str(e)}")