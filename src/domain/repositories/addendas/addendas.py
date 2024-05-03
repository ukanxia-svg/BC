from domain.entities.addendas.addendas import Addenda, ControlsForAddenda, RegistersAddendasHeaders, RegistersAddendasDetails, AddendaControl
from domain.entities.customers.customers import Customers
from sqlmodel import select
from sqlalchemy import MetaData, Table

from domain.entities.filter import FilterBilling

from domain.utils.constants import SCHEMA_BILLING

class AddendasRepository:
    def create_table(self, tableName):
        return Table(
            tableName,
            self.metadata,
            autoload_with=self.session_manager.session.bind,
            schema=SCHEMA_BILLING,
        )
    
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager
        self.metadata = MetaData()
    
    def addenda_add(self, addenda: Addenda) -> None:
        self.session_manager.session.add(addenda)

    def addendas_get(self, filter: FilterBilling) -> None:
        ObjectStatus = self.create_table("object_status")
        CatStatus = self.create_table("cat_status")

        query = select(
            Addenda.addenda_name,
            Customers.name,
            CatStatus.c.name
        ).join(
            Customers, Addenda.addenda_customer_id == Customers.customer_id
        ).join(
            ObjectStatus, Addenda.object_status_id == ObjectStatus.c.object_status_id
        ).join(
            CatStatus, ObjectStatus.c.cat_status_id == CatStatus.c.cat_status_id
        )

        if(filter.customer_ids):
            query = query.where(Addenda.addenda_customer_id.in_(filter.customer_ids.split(",")))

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

    def controls_for_addenda_get(self, client_id, addenda_id):
        
        query = select(
            ControlsForAddenda
        ).join(
            Addenda, Addenda.addenda_id == ControlsForAddenda.addenda_id
        )
        
        if(client_id):
            query = query.where(Addenda.addenda_customer_id == client_id)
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