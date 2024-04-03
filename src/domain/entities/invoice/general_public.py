from typing import TYPE_CHECKING, Optional, List
from ..base_entity import ModelBase
from sqlmodel import Field, Relationship
import uuid
from domain.utils.constants import SCHEMA_BILLING

if TYPE_CHECKING:
    from src.domain.entities.invoice.invoices import Invoices


class GeneralPublic(ModelBase, table=True):
    __tablename__ = "general_public"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    general_public_id: uuid.UUID = Field(primary_key=True, default=None)
    document_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.invoices.invoice_id"
    )
    cat_meses_sat_id: uuid.UUID = Field(default=None)
    cat_periodicidad_sat_id: uuid.UUID = Field(default=None)
    year: str = Field(default=None)
    object_status_id: uuid.UUID = Field(default=None)
    created_by: str = Field(default=None)
    updated_by: str = Field(default=None)
    cat_document_type_id: uuid.UUID = Field(default=None)

    invoice_general_public: List["Invoices"] = Relationship(
        back_populates="link_invoices_general_public"
    )
