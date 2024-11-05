from typing import Optional

from sqlmodel import Field, Relationship
from ..base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING
import uuid
from typing import TYPE_CHECKING, Optional


if TYPE_CHECKING:
    from domain.entities.companies.company import Company
    from domain.entities.customers.customers import Customers

class CatInvoicesOuterId(ModelBase, table=True):
    __tablename__ = "cat_invoices_outer_id"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    cat_invoice_outer_id_id: Optional[uuid.UUID] = Field(primary_key=True, default=None)
    invoice_outer_id_value: Optional[str] = Field(default=None)
    company_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.companies.company_id"
    )
    customer_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.customers.customer_id"
    )
    object_status_id: Optional[uuid.UUID] = Field(default=None)
    company: "Company" = Relationship(back_populates="linkCompanyOuter")
    link_customers: "Customers" = Relationship(back_populates="link_customers_outer")
