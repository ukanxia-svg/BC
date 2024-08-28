from datetime import date, datetime
from typing import TYPE_CHECKING, List, Optional

from domain.utils.constants import SCHEMA_BILLING
from ..base_entity import ModelBase
from sqlmodel import Field, Relationship
import uuid

if TYPE_CHECKING:
  
    from domain.entities.catalogs.cat_invoicing_types import CatInvoicingTypes  


class SubsidiaryInvoiceTypes(ModelBase, table=True):
    __tablename__ = "subsidiary_invoice_types"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "subsidiary_invoice_type_id"
    subsidiary_id: uuid.UUID = Field(default=None)
    object_status_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.object_status.object_status_id"
    )
    cat_invoice_type_id: uuid.UUID = Field(
        # primary_key=True,
        default=None, foreign_key=f"{SCHEMA_BILLING}.cat_invoice_types.cat_invoice_type_id"
    )
    subsidiary_invoice_type_id: uuid.UUID = Field(
        default=None, primary_key=True
    )    

    cat_invoice_type: Optional["CatInvoicingTypes"] = Relationship(
        back_populates="subsidiary_invoice_types"
    )                                

