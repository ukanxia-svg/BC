import pendulum
from result import Err, Ok
from application.actions.custom_action import register_action
from domain.entities.companies.subsidiary import Subsidiaries, SubsidiaryAdress
from domain.repositories.companies.subsidiary import SubsidiariesRepository, SubsidiaryAdress
from domain.utils.constants import TZ
from infrastructure.session_manager import SessionManager

@register_action("system.subsidiary.created")
def create_subsidiary(information, context):
    try:
        with SessionManager() as session_manager:
            user = context["email"]
            subsidiary  = information
            data_subsidiary = Subsidiaries(**subsidiary )
            data_subsidiary.created_by = user
            data_subsidiary.created_at = pendulum.now(tz=TZ)
            repository = SubsidiariesRepository(Subsidiaries, session_manager)
            repository.subsidiary_add(data_subsidiary)                      
            return Ok("Subsidiary created successfully")
    except Exception as e:
        return Err(f"Error: no se ha completado la replica de datos\n {str(e)}")

@register_action("system.subsidiary.updated")
def create_subsidiary(information, context):
    try:
        with SessionManager() as session_manager:
            user = context["email"]
            subsidiary  = information
            data_subsidiary = Subsidiaries(**subsidiary )
            data_subsidiary.updated_by = user
            data_subsidiary.updated_at = pendulum.now(tz=TZ)
            repository = SubsidiariesRepository(Subsidiaries, session_manager)
            repository.subsidiary_update(data_subsidiary)                      
            return Ok("Subsidiary updated successfully")
    except Exception as e:
        return Err(f"Error: no se ha completado la replica de datos\n {str(e)}")

@register_action("system.subsidiary-address.created")
def create_subsidiary_address(information, context):
    try:
        with SessionManager() as session_manager:
            user = context["email"]
            data = information

            subsidiary_adress = SubsidiaryAdress(**data)
            subsidiary_adress.created_by = user
            subsidiary_adress.created_at = pendulum.now(tz=TZ)

            cat_object_repository = SubsidiariesRepository(SubsidiaryAdress, session_manager)
            cat_object_repository.subsidiary_address_add(subsidiary_adress)

            return Ok("Subsidiary_Address created successfully")
    except Exception as e:
        return Err(f"Error: no se ha completado la replica de datos\n {str(e)}")

@register_action("system.subsidiary-address.updated")
def update_subsidiary_address(information, context):
    try:
        with SessionManager() as session_manager:
            user = context["email"]
            data = information

            subsidiary_adress = SubsidiaryAdress(**data)

            subsidiary_adress.updated_by = user
            subsidiary_adress.updated_at = pendulum.now(tz=TZ)

            cat_object_repository = SubsidiariesRepository(SubsidiaryAdress, session_manager)
            cat_object_repository.subsidiary_address_update(subsidiary_adress)
            return Ok("Subsidiary_Address updated successfully")
    except Exception as e:
        return Err(f"Error: no se ha completado la replica de datos\n {str(e)}")
    