from domain.entities.addendas.addendas import Addenda, ControlsForAddenda, RegistersAddendasHeaders, RegistersAddendasDetails, AddendaControl
from domain.utils.status_enums import Facturas
from domain.entities.invoice.invoices import Invoices
from domain.entities.customers.customers import Customers
from domain.entities.catalogs.object_status import ObjectStatus
from domain.entities.catalogs.cat_status import CatStatus
from sqlmodel import select, func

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

        if(not(filter.customer_ids or filter.object_status_id)):
            return []
        if filter.customer_id:
            query = query.where(Addenda.addenda_customer_id == filter.customer_id)
        if(filter.customer_ids):
            query = query.where(Addenda.addenda_customer_id.in_(filter.customer_ids.split(",")))
        if(filter.object_status_id):
            query = query.where(Addenda.object_status_id == filter.object_status_id)

        return self.session_manager.session.exec(query).all()
    
    def update_addenda(self, newAddenda: Addenda):
        query = select(Addenda).where(Addenda.addenda_id == newAddenda.addenda_id)
        currAddenda = self.session_manager.session.exec(query).one()
        
        currAddenda.addenda_customer_id = newAddenda.addenda_customer_id
        currAddenda.addenda_name = newAddenda.addenda_name
        currAddenda.object_status_id = newAddenda.object_status_id

        self.session_manager.session.add(currAddenda)
        self.session_manager.session.commit()
        self.session_manager.session.refresh(currAddenda) 

    def delete_addenda(self, addendaId):
        query = select(ControlsForAddenda).where(ControlsForAddenda.addenda_id == addendaId)
        addendaControls = self.session_manager.session.exec(query).all()

        for control in addendaControls:
            self.session_manager.session.delete(control)

        query = select(Addenda).where(Addenda.addenda_id == addendaId)
        currAddenda = self.session_manager.session.exec(query).one()

        self.session_manager.session.delete(currAddenda)
        self.session_manager.session.commit()

    def is_addenda_used(self, addendaId):
        query = select(
                RegistersAddendasHeaders.addenda_id
            ).join(
                Invoices, Invoices.invoice_id == RegistersAddendasHeaders.invoice_id
            ).where(
                RegistersAddendasHeaders.addenda_id == addendaId,
            ).where(
                Invoices.object_status_id != Facturas.CANCELADO.value
            )
        register_addendas_headers = self.session_manager.session.scalar(
           select(func.count()).select_from(query)
        )

        query = select(
                RegistersAddendasDetails
            ).join(
                Invoices, Invoices.invoice_id == RegistersAddendasDetails.invoice_id
            ).where(
                RegistersAddendasDetails.addenda_id == addendaId
            ).where(
                Invoices.object_status_id != Facturas.CANCELADO.value
            )
        register_addendas_details = self.session_manager.session.scalar(
            select(func.count()).select_from(query)
        )

        if(register_addendas_headers > 0 or register_addendas_details > 0): return False

        return True
    
class ControlsForAddendaRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def controls_for_addenda_add(self, controlsForAddenda: ControlsForAddenda):
        self.session_manager.session.add(controlsForAddenda)

    def controls_for_addenda_get(self, customer_id, addenda_id):
        query = select(            
            ControlsForAddenda.controls_for_addenda_id,
            ControlsForAddenda.pac_name,
            ControlsForAddenda.control_position,
            ControlsForAddenda.default_value,
            ControlsForAddenda.is_control_required,
            ControlsForAddenda.control_index,
            ControlsForAddenda.label,
            ControlsForAddenda.max_length,
            AddendaControl.addenda_control_id,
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
    
    def delete_addenda_controls_by_addenda(self, addendaId):
        query = select(ControlsForAddenda).where(ControlsForAddenda.addenda_id == addendaId)
        deletedControls = self.session_manager.session.exec(query).all()

        for control in deletedControls:
            queryHeaders = select(RegistersAddendasHeaders).where(RegistersAddendasHeaders.control_for_addenda_id == control.controls_for_addenda_id)
            queryDetails = select(RegistersAddendasDetails).where(RegistersAddendasDetails.control_for_addenda_id == control.controls_for_addenda_id)

            for header in self.session_manager.session.exec(queryHeaders).all():
                self.session_manager.session.delete(header)
            for detail in self.session_manager.session.exec(queryDetails).all():
                self.session_manager.session.delete(detail)

            self.session_manager.session.delete(control)

        self.session_manager.session.commit()

    def delete_addenda_control_by_addenda(self, controlId):
        query = select(ControlsForAddenda).where(ControlsForAddenda.addenda_control_id == controlId)
        deletedControl = self.session_manager.session.exec(query).one()

        self.session_manager.session.delete(deletedControl)
        self.session_manager.session.commit()
    
class RegisterAddendasRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager
    
    def add_header_register(self, register: RegistersAddendasHeaders):
        self.session_manager.session.add(register)

    def add_details_register(self, register: RegistersAddendasDetails):
        self.session_manager.session.add(register)