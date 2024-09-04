import uuid
from typing import Optional
from sqlmodel import SQLModel, Field
from decimal import Decimal
from pydantic import BaseModel
from math import ceil


class ResponseInvoice(BaseModel):
    invoice_id: uuid.UUID = Field(default=None)
    folio: Optional[str] = Field(default=None)
    amount: Optional[Decimal] = Field(default=None)
    amount_related: Optional[Decimal] = Field(default=None)
    amount_to_relate: Optional[Decimal] = Field(default=None)
    tax_id: Optional[uuid.UUID] = Field(default=None)
    tax_percentage: Optional[str] = Field(default=None)
    currency_name: Optional[str] = Field(default=None)
    currency_symbol: Optional[str] = Field(default=None)
    currency_id: Optional[uuid.UUID] = Field(default=None)
    company_id: uuid.UUID = Field(default=None)
    company_name: Optional[str] = Field(default=None)
    customer_id: Optional[uuid.UUID] = Field(default=None)
    object_status_id: uuid.UUID = Field(default=None)
    invoice_status: Optional[str] = Field(default=None)
    invoice_date: Optional[str] = Field(default=None)
    contract_name: Optional[str] = Field(default=None)


class ResponsePayment(BaseModel):
    payment_date: Optional[str] = Field(default=None)
    payment_id: uuid.UUID = Field(default=None)
    company_id: uuid.UUID = Field(default=None)
    amount: Optional[Decimal] = Field(default=None)
    amount_related: Optional[Decimal] = Field(default=None)
    amount_to_relate: Optional[Decimal] = Field(default=None)
    tax_id: Optional[uuid.UUID] = Field(default=None)
    tax_percentage: Optional[str] = Field(default=None)
    financial_expense: Optional[Decimal] = Field(default=None)
    retention: Optional[Decimal] = Field(default=None)
    currency_name: Optional[str] = Field(default=None)
    currency_symbol: Optional[str] = Field(default=None)
    currency_id: Optional[uuid.UUID] = Field(default=None)
    customer_id: Optional[uuid.UUID] = Field(default=None)
    sap_reference: Optional[str] = Field(default=None)
    payment_status: Optional[str] = Field(default=None)
    object_status_id: uuid.UUID = Field(default=None)
    financial_expense_apply: Optional[bool] = Field(default=False)


class Pagination(BaseModel):
    total_records: Optional[int] = Field(default=0)
    page: Optional[int] = Field(default=0)
    per_page: Optional[int] = Field(default=0)
    total_pages: Optional[int] = Field(default=0)
    next_page: Optional[int] = Field(default=0)
    prev_page: Optional[int] = Field(default=0)
    has_next: Optional[bool] = Field(default=False)
    has_prev: Optional[bool] = Field(default=False)

    def __init__(self, **kwargs):
        BaseModel.__init__(self, **kwargs)
        self.make_pagination()

    def make_pagination(self):
        iterated_records = self.page * self.per_page
        self.total_pages = (
            ceil(self.total_records / self.per_page) if self.per_page > 0 else 0
        )
        self.next_page = (
            self.page + 1 if iterated_records < self.total_records else None
        )
        self.prev_page = self.page - 1 if iterated_records > self.per_page else None
        self.has_next = not not self.next_page
        self.has_prev = not not self.prev_page
