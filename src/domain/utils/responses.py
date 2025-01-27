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
    customer_integration_id: Optional[uuid.UUID] = Field(default=None)
    short_name: Optional[str] = Field(default=None)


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
    type_currency: Optional[str] = Field(default=None)
    currency_symbol: Optional[str] = Field(default=None)
    currency_id: Optional[uuid.UUID] = Field(default=None)
    customer_id: Optional[uuid.UUID] = Field(default=None)
    sap_reference: Optional[str] = Field(default=None)
    bank_account: Optional[str] = Field(default=None)
    payment_status: Optional[str] = Field(default=None)
    object_status_id: uuid.UUID = Field(default=None)
    financial_expense_apply: Optional[bool] = Field(default=False)
    cat_banking_institution_id: uuid.UUID = Field(default=None)
    cat_banking_name:Optional[str] = Field(default=None)
    customer_integration_id: Optional[uuid.UUID] = Field(default=None)
    short_name: Optional[str] = Field(default=None)
    payment_method: Optional[str] = Field(default=None)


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


class PaginationTest:
    def __init__(self, session: Session, query: Type[select], page: int, per_page: int):
        self._session = session
        self.query = query
        self.page = page
        self.per_page = per_page
        self.total_records = self._get_total_records()
        self.items = self._get_paginated_items()

    def _get_total_records(self) -> int:
        """Obtiene el número total de registros para la consulta."""
        result = self._session.exec(
            select(func.count()).select_from(self.query)
        ).one()
        return result

    def _get_paginated_items(self) -> List[Dict]:
        """Obtiene los registros paginados para la consulta."""
        offset = (self.page - 1) * self.per_page
        return self._session.exec(
            self.query.offset(offset).limit(self.per_page)
        ).all()

    @property
    def total_pages(self) -> int:
        """Calcula el número total de páginas."""
        return (self.total_records + self.per_page - 1) // self.per_page

    @property
    def has_next(self) -> bool:
        """Determina si hay una página siguiente."""
        return self.page < self.total_pages

    @property
    def has_prev(self) -> bool:
        """Determina si hay una página anterior."""
        return self.page > 1

    @property
    def next_page(self) -> int:
        """Obtiene el número de la página siguiente."""
        return self.page + 1 if self.has_next else None

    @property
    def prev_page(self) -> int:
        """Obtiene el número de la página anterior."""
        return self.page - 1 if self.has_prev else None
