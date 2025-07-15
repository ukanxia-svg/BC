from sqlalchemy import update
from sqlmodel import select, or_
from domain.entities.catalogs.cat_states import CatStates
from infrastructure.session_manager import SessionManager


class CatStatesRepository:
    def __init__(self, session_manager: SessionManager):
        self.session_manager = session_manager
        
        
    def cat_state_add(self, state_data: CatStates):
        self.session_manager.session.add(state_data)
        self.session_manager.session.flush()

    def cat_state_update(self, state_data: CatStates):
        query = select(CatStates).where(CatStates.cat_state_id == state_data.cat_state_id)
        state = self.session_manager.session.exec(query).all()
        if state:
            query = update(CatStates).where(CatStates.cat_state_id == state_data.cat_state_id).values(
                name=state_data.name,
                short_name=state_data.short_name,
                long_name=state_data.long_name,
                cat_country_id=state_data.cat_country_id,
                cod_initial=state_data.cod_initial,
                cod_final=state_data.cod_final,
                object_status_id=state_data.object_status_id,
                updated_by=state_data.updated_by,
                updated_at=state_data.updated_at
            )
            self.session_manager.session.exec(query)
            self.session_manager.session.flush()
        else:
            raise Exception(f"Estado cat_state_id={state_data.cat_state_id} no encontrado")
        
    def get_cat_state_invoice_request(self, state):
        query = select(CatStates).where(
            or_(
                CatStates.name == state,
                CatStates.short_name == state
            )
        )
        result = self.session_manager.session.exec(query).first()
        if not result:
            raise ValueError(f"No se encontro un estado que coincida")
        return result