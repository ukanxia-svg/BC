from datetime import datetime
from typing import TYPE_CHECKING, List
from domain.utils.constants import SCHEMA_BILLING
from ..base_entity import ModelBase
from sqlmodel import Field, Relationship
import uuid

class PolicySetup(ModelBase, table=True):
    __tablename__ = "billing_policy_setup"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    billing_policy_setup_id: uuid.UUID = Field(primary_key=True, default=None)
    name: str = Field(default=None)
    description: str = Field(default=None)
    cat_invoice_type_id: uuid.UUID = Field(default=None)
    cat_invoice_subcategory_id: uuid.UUID = Field(default=None)
    cat_invoice_operation_class_id: uuid.UUID = Field(default=None)
    cat_payment_invoice_id: uuid.UUID = Field(default=None)
    electronic_accounting_registry: str = Field(default=None)
    object_status_id: uuid.UUID = Field(default=None)
    created_by: str = Field(default=None)
    updated_by: str = Field(default=None)