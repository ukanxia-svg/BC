from typing import TYPE_CHECKING, Optional
from sqlmodel import Field,SQLModel
import uuid
from decimal import Decimal
from datetime import datetime
from .base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING


class PaymentInvoice(ModelBase, table=True):
    __tablename__="payment_invoice"
    __table_args__ = {"schema":SCHEMA_BILLING, "extend_existing":True}
    __primary_key__ ="payment_invoice_id"
    payment_invoice_id: uuid.UUID = Field(primary_key=True,default=None)
    payment_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.payment.payment_id")
    invoice_id: uuid.UUID =  Field(default=None, foreign_key=f"{SCHEMA_BILLING}.invoices.invoice_id")
    customer_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.customers.customer_id")
    company_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.companies.company_id")
    subsidiary_id: uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.subsidiaries.subsidiary_id")
    amount_related:float = Field()
    tax_id:Optional[uuid.UUID]= Field(default=None, foreign_key=f"{SCHEMA_BILLING}.cat_taxes.cat_tax_id")
    conversion_type_id:Optional[uuid.UUID] = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.conversion_type.conversion_type_id")
    exchange_rate:Optional[Decimal]= Field(default=1)
    reference_bankfeed:str= Field()
    payment_date:datetime = Field()
    cat_moneda_sat_id:uuid.UUID =Field(default=None, foreign_key=f"{SCHEMA_BILLING}.cat_moneda_sat.cat_moneda_sat_id")
    payment_invoice_relation_date:datetime = Field()

class ConversionType(SQLModel, table=True):
    __tablename__ = "conversion_type"
    __table_args__ =  {"schema":SCHEMA_BILLING, "extend_existing":True}
    __primary_key__ =  "conversion_type_id"
    conversion_type_id: uuid.UUID = Field(primary_key=True,default=None)
    name: str = Field(default=None)
    operation: str = Field(default=None)
    description:str =Field(default=None)    
