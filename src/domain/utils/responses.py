import uuid
from typing import Optional
from sqlmodel import SQLModel, Field
from decimal import Decimal

class ResponseInvoice(SQLModel):
    invoice_id: uuid.UUID = Field(default=None)
    folio: Optional[str] = Field(default=None)
    amount: Optional[Decimal] = Field(default=None)
    amount_related: Optional[Decimal] = Field(default=None)
    amount_to_relate: Optional[Decimal] = Field(default=None)
    tax_id: Optional[uuid.UUID]  = Field(default=None)
    tax_percentage:  Optional[Decimal]= Field(default=None)
    currency:Optional[str] = Field(default=None)
    company_id: uuid.UUID = Field(default=None)
    company_name:Optional[str] = Field(default=None)
    customer_id: Optional[uuid.UUID] = Field(default=None)
    object_status_id: uuid.UUID = Field(default=None)
    invoice_status:Optional[str] = Field(default=None)


class ResponsePayment(SQLModel):
    payment_date:Optional[str]= Field(default=None)
    payment_id: uuid.UUID = Field(default=None)
    company_id:uuid.UUID = Field(default=None)
    amount: Optional[Decimal] = Field(default=None)
    amount_related: Optional[Decimal] = Field(default=None)
    amount_to_relate: Optional[Decimal] = Field(default=None)
    tax_id: Optional[uuid.UUID] = Field(default=None)
    tax_percentage: Optional[Decimal]= Field(default=None)
    financial_expense: Optional[Decimal] = Field(default=None)
    currency:Optional[str] = Field(default=None)
    currency_id:Optional[uuid.UUID] = Field(default=None)
    customer_id: Optional[uuid.UUID]= Field(default=None)
    sap_reference:Optional[str] = Field(default=None)
    payment_status:Optional[str] =  Field(default=None)
    object_status_id: uuid.UUID = Field(default=None)


    
    