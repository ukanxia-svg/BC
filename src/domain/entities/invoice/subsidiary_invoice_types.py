from typing import Optional
from sqlmodel import Field, Relationship, SQLModel
import uuid
from domain.entities.base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING

class SubsidiaryInvoiceTypes(ModelBase, table=True):
        __tablename__ = "subsidiary_invoice_types"
        __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}

        subsidiary_invoice_type_id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)

        subsidiary_id: Optional[uuid.UUID] = Field(
                foreign_key=f"{SCHEMA_BILLING}.subsidiaries.subsidiary_id", nullable=False
        )

        cat_invoice_type_id: Optional[uuid.UUID] = Field(
                foreign_key=f"{SCHEMA_BILLING}.cat_invoice_types.cat_invoice_type_id", nullable=False
        )

        object_status_id: Optional[uuid.UUID] = Field(
                foreign_key=f"{SCHEMA_BILLING}.object_status.object_status_id", nullable=False
        )
        cat_invoice_type: Optional["CatInvoicingTypes"] = Relationship(
                back_populates="subsidiary_invoice_types"
        )
