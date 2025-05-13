from dataclasses import dataclass, field
from typing import Optional
import uuid

from domain.entities2.base_class.base_class import BaseClass

@dataclass
class Addenda(BaseClass):
    addenda_id: Optional[uuid.UUID] = None
    addenda_name: Optional[str] = None
    addenda_customer_id: Optional[uuid.UUID] = None
    object_status_id: Optional[uuid.UUID] = None

@dataclass
class ControlsForAddenda(BaseClass):
    controls_for_addenda_id: Optional[uuid.UUID] = None
    addenda_id: Optional[uuid.UUID] = None
    addenda_control_id: Optional[uuid.UUID] = None
    is_control_required: Optional[bool] = False
    control_index: Optional[int] = None
    max_length: Optional[int] = None
    default_value: Optional[str] = None
    pac_name: Optional[str] = None
    label: Optional[str] = None
    control_position: Optional[str] = None
    object_status_id: Optional[uuid.UUID] = None

@dataclass
class AddendaControl(BaseClass):
    addenda_control_id: Optional[uuid.UUID] = None
    addenda_control_type: Optional[str] = None

@dataclass
class RegistersAddendasHeaders(BaseClass):
    registers_addendas_id: Optional[uuid.UUID] = None
    addenda_id: Optional[uuid.UUID] = None
    control_for_addenda_id: Optional[uuid.UUID] = None
    addenda_control_value: Optional[str] = None
    pac_name: Optional[str] = None
    invoice_id: Optional[uuid.UUID] = None

@dataclass
class RegistersAddendasDetails(BaseClass):
    registers_addendas_id: Optional[uuid.UUID] = None
    addenda_id: Optional[uuid.UUID] = None
    control_for_addenda_id: Optional[uuid.UUID] = None
    addenda_control_value: Optional[str] = None
    pac_name: Optional[str] = None
    invoice_id: Optional[uuid.UUID] = None
    invoice_detail_id: Optional[uuid.UUID] = None