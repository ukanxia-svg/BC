import uuid
from domain.entities.invoice.invoice_details import InvoiceDetails
from domain.entities.invoice.invoices import Invoices
from domain.utils.constants import SCHEMA_BILLING
from typing import Optional
from sqlmodel import Field, Relationship
from domain.entities.base_entity import ModelBase

class Addenda(ModelBase, table=True):
    __tablename__ = "addenda"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "addenda_id"
    addenda_id: uuid.UUID = Field(primary_key=True, default=None)
    addenda_name: Optional[str] = Field(default=None)
    addenda_customer_id: Optional[uuid.UUID] = Field(
        default=None,
        foreign_key=f"{SCHEMA_BILLING}.customers.customer_id"
    )
    object_status_id: Optional[uuid.UUID] = Field(
        default=None,
        foreign_key=f"{SCHEMA_BILLING}.object_status.object_status_id"
    )

class ControlsForAddenda(ModelBase, table=True):
    __tablename__ = "controls_for_addenda"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "controls_for_addenda_id"
    controls_for_addenda_id: uuid.UUID = Field(primary_key=True, default=None)
    addenda_id: uuid.UUID = Field(
        default=None,
        foreign_key=f"{SCHEMA_BILLING}.addenda.addenda_id"
    )
    addenda_control_id: Optional[uuid.UUID] = Field(
        default=None,
        foreign_key=f"{SCHEMA_BILLING}.addenda_control.addenda_control_id"    
    )
    is_control_required: Optional[bool] = Field(default=False)
    control_index: Optional[int] = Field(default=None)
    max_length: Optional[int] = Field(default=None)
    default_value: Optional[str] = Field(default=None)
    pac_name: Optional[str] = Field(default=None)
    label: Optional[str] = Field(default=None)
    control_position: Optional[str] = Field(default=None)
    object_status_id: Optional[uuid.UUID] = Field(
        default=None,
        foreign_key=f"{SCHEMA_BILLING}.object_status.object_status_id"
    )
    
class AddendaControl(ModelBase, table=True):
    __tablename__ = "addenda_control"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "addenda_control_id"
    addenda_control_id: uuid.UUID = Field(primary_key=True, default=None)
    addenda_control_type: str = Field(default=None)
    
class RegistersAddendasHeaders(ModelBase, table=True):
    __tablename__ = "registers_addendas_headers"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "registers_addendas_id"
    registers_addendas_id: uuid.UUID = Field(primary_key=True, default=None)
    addenda_id: Optional[uuid.UUID] = Field(default=None)
    control_for_addenda_id: Optional[uuid.UUID] = Field(default=None)
    addenda_control_value: Optional[str] = Field(default=None)
    pac_name: Optional[str] = Field(default=None)
    invoice_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.invoices.invoice_id")
    addenda_header_invoice: "Invoices" = Relationship(back_populates="link_addenda_header_invoice")

    
class RegistersAddendasDetails(ModelBase, table=True):
    __tablename__ = "registers_addendas_details"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "registers_addendas_id"
    registers_addendas_id: uuid.UUID = Field(primary_key=True, default=None)
    addenda_id: Optional[uuid.UUID] = Field(default=None)
    control_for_addenda_id: Optional[uuid.UUID] = Field(default=None)
    addenda_control_value: Optional[str] = Field(default=None)
    pac_name: Optional[str] = Field(default=None)
    invoice_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.invoices.invoice_id")
    invoice_detail_id: Optional[uuid.UUID] = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.invoice_details.invoice_detail_id")
    addenda_header_invoice_details: "Invoices" = Relationship(back_populates="link_addenda_header_invoice_details")
    addenda_details_invoice: "InvoiceDetails" = Relationship(back_populates="link_addenda_details_invoice")