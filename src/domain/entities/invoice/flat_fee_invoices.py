from decimal import Decimal
from datetime import datetime
from typing import Optional
from uuid import UUID, uuid4
from domain.utils.constants import SCHEMA_BILLING

from sqlmodel import Field, SQLModel


class FlatFeeInvoices(SQLModel, table=True):
    __tablename__ = "flat_fee_invoices"
    __table_args__ = { "schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "flat_fee_invoice_id"
    
    flat_fee_invoice_id: UUID = Field(
        primary_key=True,
        default_factory=uuid4,
        description="ID único de la factura de iguala"
    )
    
    flat_fee_id: UUID = Field(
        foreign_key=f"{SCHEMA_BILLING}.flat_fees.flat_fee_id",
        description="ID de la iguala relacionada"
    )
    
    invoice_id: UUID = Field(
        foreign_key=f"{SCHEMA_BILLING}.invoices.invoice_id",
        description="ID de la factura relacionada"
    )
    
    subtotal_amount: Optional[Decimal] = Field(
        default=Decimal("0"),
        description="Monto subtotal"
    )
    
    object_status_id: Optional[UUID] = Field(
        default=None,
        foreign_key=f"{SCHEMA_BILLING}.object_status.object_status_id",
        description="ID del estado del objeto"
    )
    
    created_by: Optional[str] = Field(
        default=None,
        max_length=100,
        description="Usuario que creó el registro"
    )
    
    updated_by: Optional[str] = Field(
        default=None,
        max_length=100,
        description="Usuario que actualizó el registro"
    )
    
    created_at: Optional[datetime] = Field(
        default=None,
        description="Fecha y hora de creación"
    )
    
    updated_at: Optional[datetime] = Field(
        default=None,
        description="Fecha y hora de última actualización"
    )

    class Config:
        from_attributes = True
        arbitrary_types_allowed = True
