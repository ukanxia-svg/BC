from datetime import datetime
from typing import Optional, TYPE_CHECKING
from sqlmodel import Field, Relationship, SQLModel
import uuid

from domain.entities.base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING

if TYPE_CHECKING:
    from domain.entities.catalogs.cat_invoicing_types import CatInvoicingTypes

class SubsidiaryInvoiceTypes(ModelBase, table=True):
    __tablename__ = "subsidiary_invoice_types"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "subsidiary_invoice_type_id"

    # Campos del modelo
    subsidiary_invoice_type_id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    subsidiary_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.subsidiaries.subsidiary_id")
    cat_invoice_type_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.cat_invoice_types.cat_invoice_type_id")
    object_status_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.object_status.object_status_id")

    # Relación con CatInvoicingTypes
    cat_invoice_type: Optional["CatInvoicingTypes"] = Relationship(back_populates="subsidiary_invoice_types")

