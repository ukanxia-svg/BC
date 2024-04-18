from domain.entities.addendas.addendas import Addenda, ControlsForAddenda, RegistersAddendasHeaders, RegistersAddendasDetails
from sqlmodel import select

class AddendasRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager
    
    def addenda_add(self, addenda: Addenda) -> None:
        self.session_manager.session.add(addenda)

    def addendas_get(self):
        query = select(Addenda)
        return self.session_manager.session.exec(query).all()
    
    def update_addenda_status(self, addendaId, addendaNewStatus):
        query = select(Addenda).where(Addenda.addenda_id == addendaId)
        currAddenda = self.session_manager.session.exec(query).one()
        currAddenda.object_status_id = addendaNewStatus
        self.session_manager.session.add(currAddenda)
        self.session_manager.session.commit()

class ControlsForAddendaRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def controls_for_addenda_add(self, controlsForAddenda: ControlsForAddenda):
        self.session_manager.session.add(controlsForAddenda)

    def controls_for_addenda_get(self):
        query = select(ControlsForAddenda)

        return self.session_manager.session.exec(query).all()
    
class RegisterAddendasRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager
    
    def add_header_register(self, register: RegistersAddendasHeaders):
        self.session_manager.session.add(register)

    def add_details_register(self, register: RegistersAddendasDetails):
        self.session_manager.session.add(register)