from typing import TYPE_CHECKING, Optional, List
from ..base_entity import ModelBase
from sqlmodel import Field, Relationship
import uuid
from domain.utils.constants import SCHEMA_BILLING

if TYPE_CHECKING:
    from src.domain.entities.invoice.invoices import Invoices
    from src.domain.entities.catalogs.cat_invoicing_types import CatInvoicingTypes
    from src.domain.entities.catalogs.cat_invoice_subcategories import CatInvoiceSubTypes
    from src.domain.entities.catalogs.cat_invoice_operation_class import CatInvoiceOperationClass
    from src.domain.entities.catalogs.cat_payment_invoice import CatPaymentInvoice


class InvoiceClassification(ModelBase, table=True):
    __tablename__ = "invoice_classification"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    invoice_classification_id: uuid.UUID = Field(primary_key=True, default=None)
    invoice_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.invoices.invoice_id"
    )
    cat_invoice_type_id: uuid.UUID = Field(default=None)
    cat_invoice_subcategory_id: uuid.UUID = Field(default=None)
    cat_invoice_operation_class_id: uuid.UUID = Field(default=None)
    cat_payment_invoice_id: uuid.UUID = Field(default=None)
    invoice_id: uuid.UUID = Field(default=None, foreign_key="BILLING-COLLECT.invoices.invoice_id")
    cat_invoice_type_id: uuid.UUID = Field(default=None, foreign_key="BILLING-COLLECT.cat_invoice_types.cat_invoice_type_id")
    cat_invoice_subcategory_id: uuid.UUID = Field(default=None, foreign_key="BILLING-COLLECT.cat_invoice_subcategories.cat_invoice_subcategory_id")
    cat_invoice_operation_class_id: uuid.UUID = Field(default=None, foreign_key="BILLING-COLLECT.cat_invoice_operation_class.cat_invoice_operation_class_id")
    cat_payment_invoice_id: uuid.UUID = Field(default=None, foreign_key="BILLING-COLLECT.cat_payment_invoice.cat_payment_invoice_id")
    object_status_id: uuid.UUID = Field(default=None)
    created_by: str = Field(default=None)
    updated_by: str = Field(default=None)

    invoice_classification : List["Invoices"] = Relationship(back_populates="link_invoices_clasification")
    invoice_type : List["CatInvoicingTypes"] = Relationship(back_populates="link_invoice_type")
    invoice_subcategories : List["CatInvoiceSubTypes"] = Relationship(back_populates="link_invoice_subcategories")
    invoice_operation_class : List["CatInvoiceOperationClass"] = Relationship(back_populates="link_invoice_operation_class")
    invoice_payment_invoice : List["CatPaymentInvoice"] = Relationship(back_populates="link_invoice_payment_invoice")
