from typing import TYPE_CHECKING, Optional
from sqlmodel import Field,SQLModel
import uuid
from decimal import Decimal
from datetime import datetime
from .base_entity import ModelBase
import pendulum

from domain.utils.constants import SCHEMA_BILLING

def mexico_current_time():
    timezone = "America/Mexico_City"
    return pendulum.now(timezone)

class PaymentInvoice(ModelBase, table=True):
    __tablename__="payment_invoice"
    __table_args__ = {"schema":SCHEMA_BILLING, "extend_existing":True}
    __primary_key__ ="payment_invoice_id"
    payment_invoice_id: uuid.UUID = Field(primary_key=True,default=None)
    payment_id: uuid.UUID = Field(default=None, foreign_key="BILLING-COLLECT.payment.payment_id")
    invoice_id: uuid.UUID =  Field(default=None, foreign_key="BILLING-COLLECT.invoices.invoice_id")
    customer_id: uuid.UUID = Field(default=None, foreign_key="BILLING-COLLECT.customers.customer_id")
    company_id: uuid.UUID = Field(default=None, foreign_key="BILLING-COLLECT.companies.company_id")
    subsidiary_id: uuid.UUID = Field(default=None, foreign_key="BILLING-COLLECT.subsidiaries.subsidiary_id")
    amount_related:float = Field()
    tax_id:Optional[uuid.UUID]= Field(default=None, foreign_key="BILLING-COLLECT.cat_taxes.cat_tax_id")
    conversion_type_id:Optional[uuid.UUID] = Field(default=None, foreign_key="BILLING-COLLECT.conversion_type.conversion_type_id")
    exchange_rate:Optional[Decimal]= Field(default=1)
    reference_bankfeed:str= Field()
    payment_date:datetime = Field()
    cat_moneda_sat_id:uuid.UUID =Field(default=None, foreign_key="BILLING-COLLECT.cat_moneda_sat.cat_moneda_sat_id")

class ConversionType(SQLModel, table=True):
    __tablename__ = "conversion_type"
    __table_args__ =  {"schema":SCHEMA_BILLING, "extend_existing":True}
    __primary_key__ =  "conversion_type_id"
    conversion_type_id: uuid.UUID = Field(primary_key=True,default=None)
    name: str = Field(default=None)
    operation: str = Field(default=None)
    description:str =Field(default=None)
    
class Subsidiaries(SQLModel, table=True):
    __tablename__ = "subsidiaries"
    __table_args__ =  {"schema":SCHEMA_BILLING, "extend_existing":True}
    __primary_key__ =  "subsidiary_id"
    subsidiary_id: uuid.UUID = Field(primary_key=True,default=None)
    short_name: str = Field(default=None)
    name: str = Field(default=None)
    long_name:str =Field(default=None) 

"""
class Invoice(ModelBase, table=True):
    __tablename__ = "invoices"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key__ = "invoice_id"
    invoice_id : uuid.UUID = Field(primary_key=True, default=None)
    folio : str = Field(default=None)
    customer_id : uuid.UUID = Field(default=None)
    object_status_id : uuid.UUID = Field(default=None, foreign_key="BILLING-COLLECT.object_status.object_status_id")
    company_id : uuid.UUID = Field(default=None, foreign_key='BILLING-COLLECT.companies.company_id')
    subsidiary_id : uuid.UUID = Field(default=None)
    date_invoice : str = Field(default=None)
    date_create : str = Field(default=None)
    date_upgrade : str = Field(default=None)
    subtotal : str = Field(default=None)
    total : str = Field(default=None)
    iva_amount : str = Field(default=None)
    ieps_amount : str = Field(default=None)
    iva_amount_withheld : str = Field(default=None)
    iva_cat_taxes_id : Optional[uuid.UUID] = Field(default=None, foreign_key="BILLING-COLLECT.cat_taxes.cat_tax_id")
    ieps_cat_taxes_id : uuid.UUID = Field(default=None)
    withheld_iva_cat_taxes_id : uuid.UUID = Field(default=None)
    cat_metodopago_sat_id : uuid.UUID = Field(default=None)
    cat_formapago_sat_id : uuid.UUID = Field(default=None)
    cat_moneda_sat_id : uuid.UUID = Field(default=None, foreign_key="BILLING-COLLECT.cat_moneda_sat.cat_moneda_sat_id")
    business_area : str = Field(default=None)
    observations : str = Field(default=None)
    exchange_rate : str = Field(default=None)
    payment_condition : str = Field(default=None)
    cost_center : str = Field(default=None)
    is_electronic : str = Field(default=None)
    requesting_user : str = Field(default=None)
    discount : str = Field(default=None)
    cat_invoice_outer_id_id : uuid.UUID = Field(default=None)
    created_by : str = Field(default=None)
    updated_by : str = Field(default=None)
  


class Payment(ModelBase, table=True):
    __tablename__ = "payment"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key__ = "payment_id"
    payment_id: uuid.UUID = Field(primary_key=True, default=None)
    payment_date: Optional[datetime] = Field(default_factory=mexico_current_time)
    customer_id: Optional[uuid.UUID] = Field(default=None)
    subsidiary_id: Optional[uuid.UUID] = Field(default=None)
    company_id: Optional[uuid.UUID] = Field(default=None)
    total_amount: Optional[Decimal] = Field(default=None)
    subtotal_amount: Optional[Decimal] = Field(default=None)
    cat_tax_id: Optional[uuid.UUID] = Field(default=None, foreign_key="BILLING-COLLECT.cat_taxes.cat_tax_id")
    tax_amount: Optional[int] = Field(default=None)
    financial_expense: Optional[Decimal] = Field(default=None)
    serial_number: Optional[str] = Field(default=None)
    description: Optional[str] = Field(default=None)
    bank_account: Optional[str] = Field(default=None)
    bank_link: Optional[str] = Field(default=None)
    cat_formapago_sat_id: Optional[uuid.UUID] = Field(default=None)
    cat_banking_institution_id: Optional[uuid.UUID] = Field(default=None)
    cat_moneda_sat_id: Optional[uuid.UUID] = Field(default=None, foreign_key="BILLING-COLLECT.cat_moneda_sat.cat_moneda_sat_id")
    customers_reference_key: Optional[str] = Field(default=None)
    reference_bankfeed: Optional[str] = Field(default=None)
    object_status_id: Optional[uuid.UUID] = Field(default=None, foreign_key="BILLING-COLLECT.object_status.object_status_id")
    created_by: Optional[str] = Field(default=None)
    updated_by: Optional[str] = Field(default=None)

    
    
class ObjectStatus(ModelBase, table=True):
    __tablename__ ="object_status"
    __table_args__ = {"schema": SCHEMA_BILLING,"extend_existing": True}
    __primary_key__ ="object_status_id"
    object_status_id: uuid.UUID = Field(primary_key=True, default=None)
    cat_status_id: uuid.UUID = Field(default=None)


class CatStatus(ModelBase, table=True):
    __tablename__="cat_status"
    __table_args__ = {"schema":SCHEMA_BILLING, "extend_existing":True}
    __primary_key__ =  "cat_status_id"
    cat_status_id:uuid.UUID= Field(primary_key=True, default=None)
    name:Optional[str] = Field(default=None)
    
    
class CatMonedaSAT(ModelBase, table=True):
    __tablename__ = "cat_moneda_sat"
    __table_args__ = {"schema":SCHEMA_BILLING,"extend_existing":True}
    __primary_key__ = "cat_moneda_sat_id"
    cat_moneda_sat_id:uuid.UUID= Field(primary_key=True, default=None)
    c_moneda:Optional[str]= Field(default=None)
    long_name:Optional[str] =  Field(default=None)

class CatTaxes(ModelBase, table=True):
    __tablename__= "cat_taxes"
    __table_args__= {"schema":SCHEMA_BILLING, "extend_existing":True}
    __primary_key__="cat_tax_id"
    cat_tax_id: uuid.UUID=  Field(primary_key=True,default=None)
    name:Optional[str] = Field(default=None)
    tax_percentage:Optional[str]= Field(default=None)

    
        
class ConversionType(SQLModel, table=True):
    __tablename__ = "conversion_type"
    __table_args__ =  {"schema":SCHEMA_BILLING, "extend_existing":True}
    __primary_key__ =  "conversion_type_id"
    conversion_type_id: uuid.UUID = Field(primary_key=True,default=None)
    name: str = Field(default=None)
    operation: str = Field(default=None)
    description:str =Field(default=None)
    
class Customer(SQLModel, table=True):
    __tablename__ = "customers"
    __table_args__ =  {"schema":SCHEMA_BILLING, "extend_existing":True}
    __primary_key__ =  "customer_id"
    customer_id: uuid.UUID = Field(primary_key=True,default=None)
    short_name: str = Field(default=None)
    name: str = Field(default=None)
    long_name:str =Field(default=None)
    
class Company(ModelBase, table=True):
    __tablename__ = "companies"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key__ =  "company_id"
    company_id : uuid.UUID = Field(primary_key=True, default=None)
    name : str = Field(default=None)
    short_name : str = Field(default=None)
    long_name:str =Field(default=None)
 
    
 """
    
