from sqlmodel import Field
from typing import TYPE_CHECKING
from sqlmodel import Field, Relationship
from ..base_entity import ModelBase
import uuid
from domain.utils.constants import SCHEMA_BILLING
from domain.entities.catalogs.cat_object import CatObjects

if TYPE_CHECKING:
    from domain.entities.catalogs.object_status import ObjectStatus
class CatStatus(ModelBase, table=True):
    __tablename__ = "cat_status"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "cat_status_id"
    cat_status_id: uuid.UUID = Field(default=None, primary_key=True)
    name: str = Field(default=None)
    short_name: str = Field(default=None)
    long_name: str = Field(default=None)

    link_cat_status: list["ObjectStatus"] = Relationship(back_populates="cat_status")
