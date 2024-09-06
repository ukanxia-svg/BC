import uuid
from typing import Any, Dict, List, Optional, Type, TypeVar, Generic
from sqlmodel import SQLModel, Field, Session, select, func
from decimal import Decimal
from pydantic import BaseModel
from math import ceil

T = TypeVar("T", bound=SQLModel)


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

class PaginationTest(BaseModel, Generic[T]):
    total_records: Optional[int] = Field(default=0)
    page: Optional[int] = Field(default=1)
    per_page: Optional[int] = Field(default=10)
    total_pages: Optional[int] = Field(default=0)
    next_page: Optional[int] = Field(default=None)
    prev_page: Optional[int] = Field(default=None)
    has_next: Optional[bool] = Field(default=False)
    has_prev: Optional[bool] = Field(default=False)
    data: Optional[Dict[str, Any]] = Field(default_factory=dict)

    def __init__(self, session: Session, model: Type[T], page: int = 1, per_page: int = 10, custom_data: Dict[str, Any] = None):
        super().__init__()
        self._session = session
        self._model = model
        self.page = page
        self.per_page = per_page
        self.data = custom_data or {}
        self._initialize_pagination()

    def _initialize_pagination(self):
        offset = (self.page - 1) * self.per_page

        self.total_records = self._session.exec(
            select(func.count()).select_from(self._model)
        ).one()

        items = self._session.exec(
            select(self._model).offset(offset).limit(self.per_page)
        ).all()

        self.data['items'] = items
        self.make_pagination()

    def make_pagination(self):
        iterated_records = self.page * self.per_page
        self.total_pages = (
            ceil(self.total_records / self.per_page) if self.per_page > 0 else 0
        )
        self.next_page = (
            self.page + 1 if iterated_records < self.total_records else None
        )
        self.prev_page = self.page - 1 if self.page > 1 else None
        self.has_next = bool(self.next_page)
        self.has_prev = bool(self.prev_page)