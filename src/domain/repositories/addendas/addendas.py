from domain.entities.addendas.addendas import Addenda, ControlsForAddenda, RegistersAddendasHeaders, RegistersAddendasDetails, AddendaControl
from domain.entities.customers.customers import Customers
from domain.entities.catalogs.object_status import ObjectStatus
from domain.entities.catalogs.cat_status import CatStatus
from sqlmodel import select

from domain.entities.filter import FilterBilling

class AddendasRepository:    
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager
    
    def addenda_add(self, addenda: Addenda) -> None:
        self.session_manager.session.add(addenda)

    def addendas_get(self, filter: FilterBilling) -> None:
        query = select(
            Addenda.addenda_id,
            Addenda.addenda_name,
            Customers.name,
            CatStatus.name
        ).join(
            Customers, Addenda.addenda_customer_id == Customers.customer_id
        ).join(
            ObjectStatus, Addenda.object_status_id == ObjectStatus.object_status_id
        ).join(
            CatStatus, ObjectStatus.cat_status_id == CatStatus.cat_status_id
        )

        if(filter.customer_ids):
            query = query.where(Addenda.addenda_customer_id.in_(filter.customer_ids.split(",")))
        else:
            return []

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

    def controls_for_addenda_get(self, customer_id, addenda_id):
        query = select(
            ControlsForAddenda.pac_name,
            ControlsForAddenda.control_position,
            ControlsForAddenda.default_value,
            ControlsForAddenda.is_control_required,
            ControlsForAddenda.control_index,
            ControlsForAddenda.label,
            ControlsForAddenda.max_length,
            AddendaControl.addenda_control_type,
            CatStatus.name
        ).join(
            Addenda, Addenda.addenda_id == ControlsForAddenda.addenda_id
        ).join(
            AddendaControl, ControlsForAddenda.addenda_control_id == AddendaControl.addenda_control_id
        ).join(
            ObjectStatus, ControlsForAddenda.object_status_id == ObjectStatus.object_status_id
        ).join(
            CatStatus, ObjectStatus.cat_status_id == CatStatus.cat_status_id
        )
        
        if(customer_id):
            query = query.where(Addenda.addenda_customer_id == customer_id)
        if(addenda_id):
            query = query.where(Addenda.addenda_id == addenda_id)

        return self.session_manager.session.exec(query).all()
    
    def get_addendas_controls(self):
        query = select(AddendaControl)

        return self.session_manager.session.exec(query).all()
    
class RegisterAddendasRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager
    
    def add_header_register(self, register: RegistersAddendasHeaders):
        self.session_manager.session.add(register)

    def add_details_register(self, register: RegistersAddendasDetails):
        self.session_manager.session.add(register)