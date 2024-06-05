from typing import TYPE_CHECKING, Optional
import uuid
from sqlmodel import Field, Relationship

from ..base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING

if TYPE_CHECKING:
    from domain.entities.companies.company import Company
class CatSeries(ModelBase, table=True):
    __tablename__ = "cat_series"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "cat_serie_id"
    cat_serie_id: uuid.UUID = Field(primary_key=True, default=None)
    name: str = Field(default=None)
    short_name: str = Field(default=None)
    long_name: str = Field(default=None)
    sender_address_id: int = Field(default=None)
    is_electronic: bool = Field(default=None)
    company_id: Optional[uuid.UUID] = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.companies.company_id")
    subsidiary_id: Optional[uuid.UUID]
    cat_document_type_id: Optional[uuid.UUID]
    object_status_id: Optional[uuid.UUID]

    company:"Company" = Relationship(back_populates="linkCatSeries")
