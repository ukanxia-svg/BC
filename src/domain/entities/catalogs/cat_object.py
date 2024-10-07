from typing import TYPE_CHECKING, List
import uuid
from sqlmodel import Field, Relationship
from domain.entities.base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING


if TYPE_CHECKING:
    from domain.entities.catalogs.object_status import ObjectStatus

class CatObjects(ModelBase, table=True):
    __tablename__ = "cat_objects"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "cat_object_id"
    cat_object_id: uuid.UUID = Field(default=None, primary_key=True)
    name: str = Field(default=None)
    short_name: str = Field(default=None)
    long_name: str = Field(default=None)

    link_cat_object: list["ObjectStatus"] = Relationship(back_populates="objects")

