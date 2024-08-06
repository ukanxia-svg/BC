import pendulum
from result import Err, Ok
from application.actions.custom_action import register_action
from domain.entities.companies.subsidiary import Subsidiaries
from domain.repositories.companies.subsidiary import SubsidiariesRepository
from domain.utils.constants import TZ
from infrastructure.session_manager import SessionManager


@register_action("system.subsidiary.created")
def create_subsidiary(information, context):
    print("---> create subsidiary", information)
    try:
        with SessionManager() as session_manager:
            usuario = context["email"]
            subsidiary = information["subsidiary"]
            data_subsidiary = Subsidiaries(**subsidiary)
            data_subsidiary.created_by = usuario
            data_subsidiary.created_at= pendulum.now(tz=TZ)
            repo_subsidiary = SubsidiariesRepository(Subsidiaries, session_manager)
            repo_subsidiary.subsidiary_add(data_subsidiary)

            return Ok("Subsidiary created successfully")
    except Exception as e:
        return Err(f"Error: No se completo la replica de la sucursal\n {str(e)}")

@register_action("system.subsidiary.updated")
def create_subsidiary(information, context):
    print("---> update subsidiary", information)
    try:
        with SessionManager() as session_manager:
            usuario = context["email"]
            subsidiary = information["subsidiary"]
            data_subsidiary = Subsidiaries(**subsidiary)
            data_subsidiary.created_by = usuario
            data_subsidiary.created_at= pendulum.now(tz=TZ)
            repo_subsidiary = SubsidiariesRepository(Subsidiaries, session_manager)
            repo_subsidiary.subsidiary_add(data_subsidiary)

            return Ok("Subsidiary updated successfully")
    except Exception as e:
        return Err(f"Error: No se completo la replica de la sucursal\n {str(e)}")