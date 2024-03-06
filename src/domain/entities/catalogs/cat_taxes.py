from typing import Optional
import uuid
from sqlmodel import SQLModel, Field


class CatTaxes(SQLModel, table=True):
    __tablename__ = "cat_taxes"
    __table_args__ = {"schema": "billing-collect", "extend_existing": True}
    __primary_key__ = "cat_tax_id"
    cat_tax_id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    cat_type_tax_id: Optional[uuid.UUID] = Field(default=None)
    name: Optional[str] = Field(default=None, max_length=100)
    tax_number: Optional[float] = Field(default=None)
    tax_percentage: Optional[float] = Field(default=None)
