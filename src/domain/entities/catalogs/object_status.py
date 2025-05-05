from typing import List, Optional, TYPE_CHECKING
from sqlmodel import Field, Relationship

from ..base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING
from domain.entities.invoice.invoices import Invoices
import uuid

if TYPE_CHECKING:
    from domain.entities.catalogs.cat_status import CatStatus
    from domain.entities.catalogs.cat_object import CatObjects

class ObjectStatus(ModelBase, table=True):
    __tablename__ = "object_status"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "object_status_id"
    object_status_id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    cat_object_id: Optional[uuid.UUID] = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.cat_objects.cat_object_id")
    cat_status_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.cat_status.cat_status_id")

    objects: "CatObjects" = Relationship(back_populates="link_cat_object")
    cat_status: "CatStatus" = Relationship(back_populates="link_cat_status")
    link_object_status: List["Invoices"] = Relationship(
        back_populates="status",
        sa_relationship_kwargs={
            "foreign_keys": "[Invoices.object_status_id]"
        }
    )
    invoices_invoice_status: List["Invoices"] = Relationship(
        back_populates="inv_status",
        sa_relationship_kwargs={
            "foreign_keys": "[Invoices.inv_object_status_id]"
        }
    )
