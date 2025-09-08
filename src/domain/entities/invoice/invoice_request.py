from typing import List, Optional
from ..base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING
from sqlmodel import Field, Relationship
import uuid
from datetime import date, datetime
from pydantic import BaseModel, field_serializer
class InvoiceRequestDetail(ModelBase, table=True):
    __tablename__ = "invoice_request_detail"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "invoice_request_detail_id"

    invoice_request_detail_id: uuid.UUID = Field(primary_key=True, default=None, alias="invoice_request_detail_id")
    invoice_request_id: uuid.UUID = Field(
        default=None, alias="invoice_request_id",
        foreign_key=f"{SCHEMA_BILLING}.invoice_request.invoice_request_id"
    )
    invoice_id: uuid.UUID = Field(default=None, alias="invoice_id")
    quantity: Optional[str] = Field(default=None, alias="quantity")
    unit_price: Optional[str] = Field(default=None, alias="unit_price")
    discount: Optional[str] = Field(default=None, alias="discount")
    producto: str = Field(default=None, alias="producto")
    medida: Optional[str] = Field(default=None, alias="medida")
    concept: Optional[str] = Field(default=None, alias="concept")
    cost_center: Optional[str] = Field(default=None, alias="cost_center")
    ieps_tax_number: Optional[str] = Field(default=None, alias="ieps_tax_number")
    cuenta_predial_numero: str = Field(default=None, alias="cuenta_predial_numero")
    ct_rfc: Optional[str] =Field(default=None, alias="ct_rfc")
    ct_name: Optional[str] =Field(default=None, alias="ct_name")
    ct_regimenfiscal: Optional[str] =Field(default=None, alias="ct_regimenfiscal")
    ct_cp: Optional[str] =Field(default=None, alias="ct_cp")
    created_by: str = Field(default=None, alias="created_by")
    updated_by: str = Field(default=None, alias="updated_by")
    created_at: str = Field(default=None, alias="created_at")
    updated_at: str = Field(default=None, alias="updated_at")

    invoice_request: Optional["InvoiceRequest"] = Relationship(back_populates="invoice_request_detail")

class InvoiceRequest(ModelBase, table=True):
    __tablename__ = "invoice_request"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}

    invoice_request_id: uuid.UUID = Field(primary_key=True, default=None, alias="invoice_request_id")
    invoice_id: uuid.UUID = Field(default=None, alias="invoice_id")
    subsidiary: uuid.UUID = Field(default=None, alias="subsidiary")
    request_id: uuid.UUID = Field(default=None, alias="request_id")
    date_request: date = Field(default=None, alias="date_request")
    process_type: Optional[str] = Field(default=None, alias="process_type")
    iva_tax_number: Optional[str] = Field(default=None, alias="iva_tax_number")
    cost_center: str = Field(default=None, alias="cost_center")
    currency: str = Field(default=None, alias="currency")
    formapago: str = Field(default=None, alias="formapago")
    ri: str = Field(default=None, alias="ri")
    contract: str = Field(default=None, alias="contract")
    exchange_rate: Optional[str] = Field(default=None, alias="exchange_rate")
    payment_invoice: str = Field(default=None, alias="payment_invoice")
    invoice_type: str = Field(default=None, alias="invoice_type")
    invoice_subcat: str = Field(default=None, alias="invoice_subcat")
    operation_class: str = Field(default=None, alias="operation_class")
    requesting_user: str = Field(default=None, alias="requesting_user")
    usocfdi: str = Field(default=None, alias="usocfdi")
    metodopago: str = Field(default=None, alias="metodopago")
    serial_number: str = Field(default=None, alias="serial_number")
    subtotal: Optional[str] = Field(default=None, alias="subtotal")
    total: Optional[str] = Field(default=None, alias="total")
    discount: Optional[str] = Field(default=None, alias="discount")
    gp_year: Optional[str] = Field(default=None, alias="gp_year")
    gp_periodicidad_sat: Optional[str] = Field(default=None, alias="gp_periodicidad_sat")
    gp_meses_sat: Optional[str] = Field(default=None, alias="gp_meses_sat")
    business_area: str = Field(default=None)
    serie: Optional[str] = Field(default=None, alias="serie")
    ticket_number: Optional[str] = Field(default=None, alias="ticket_number")
    object_status_id: Optional[uuid.UUID] = Field(default=None, alias="object_status_id")
    folio_request: Optional[str] = Field(default=None, alias="folio_request")
    company: Optional[str] = Field(default=None, alias="company")
    created_by: str = Field(default=None, alias="created_by")
    updated_by: str = Field(default=None, alias="updated_by")
    created_at: datetime = Field(default=None, alias="created_at")
    updated_at: datetime = Field(default=None, alias="updated_at")

    invoice_request_detail: List["InvoiceRequestDetail"] = Relationship(back_populates="invoice_request")
    invoice_request_relation: List["InvoiceRequestRelation"] =  Relationship(back_populates="invoice_request")
    invoice_request_customer: List["InvoiceRequestCustomer"] = Relationship(back_populates="invoice_request")


class InvoiceRequestRelation(ModelBase, table=True):
    __tablename__ = "invoice_request_relation"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}

    invoice_request_relation_id: uuid.UUID = Field(primary_key=True, default=None, alias="invoice_request_relation_id")
    invoice_request_id: uuid.UUID = Field(
        default=None, alias="invoice_request_id",
        foreign_key=f"{SCHEMA_BILLING}.invoice_request.invoice_request_id"
    )
    invoice_id: uuid.UUID = Field(default=None, alias="invoice_id")
    relation_type: str = Field(default=None, alias="relation_type")
    related_invoice: uuid.UUID = Field(default=None, alias="related_invoice")
    created_by: str = Field(default=None, alias="created_by")
    updated_by: str = Field(default=None, alias="updated_by")
    created_at: str = Field(default=None, alias="created_at")
    updated_at: str = Field(default=None, alias="updated_at")

    invoice_request: Optional[InvoiceRequest] = Relationship(back_populates="invoice_request_relation")

class InvoiceRequestCustomer(ModelBase, table=True):
    __tablename__ = "invoice_request_customer"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}

    invoice_request_customer_id: uuid.UUID = Field(primary_key=True, default=None, alias="invoice_request_customer_id")
    invoice_request_id: uuid.UUID = Field(
        default=None, alias="invoice_request_id",
        foreign_key=f"{SCHEMA_BILLING}.invoice_request.invoice_request_id"
    )
    invoice_id: uuid.UUID = Field(default=None, alias="invoice_id")
    rfc: Optional[str] = Field(default=None, alias="rfc")
    customer_name_id: Optional[uuid.UUID] = Field(default=None, alias="customer_name_id")
    customer_address_id: Optional[uuid.UUID] = Field(default=None, alias="customer_address_id")
    customer_id: Optional[uuid.UUID] = Field(default=None, alias="customer_id")
    cat_usocfdi_sat_id: Optional[uuid.UUID] = Field(default=None, alias="cat_usocfdi_sat_id")
    usocfdi_sat: Optional[str] = Field(default=None, alias="usocfdi_sat")
    cat_regimenfiscal_sat_id: Optional[uuid.UUID] = Field(default=None, alias="cat_regimenfiscal_sat_id")
    regimen_fiscal_value: Optional[str] = Field(default=None, alias="regimen_fiscal_value")
    short_name: Optional[str] = Field(default=None, alias="short_name")
    zip: Optional[str] = Field(default=None, alias="zip")
    cie_sap: Optional[str] = Field(default=None, alias="cie_sap")
    name: Optional[str] = Field(default=None, alias="name")
    street: Optional[str] = Field(default=None, alias="street")
    borough: Optional[str] = Field(default=None, alias="borough")
    indoor_number: Optional[str] = Field(default=None, alias="indoor_number")
    outdoor_number: Optional[str] = Field(default=None, alias="outdoor_number")
    cp: Optional[str] = Field(default=None, alias="cp")
    country_sat_key: Optional[str] = Field(default=None, alias="country_sat_key")
    domicilio: Optional[str] = Field(default=None, alias="domicilio")
    country: Optional[str] = Field(default=None, alias="country")
    state: Optional[str] = Field(default=None, alias="estate")
    locality: Optional[str] = Field(default=None, alias="locality")
    neighborhood: Optional[str] = Field(default=None, alias="neighborhood")
    reference_key: Optional[str] = Field(default=None, alias="reference_key")
    customer_name: Optional[str] = Field(default=None, alias="customer_name")
    account_sap: Optional[str] = Field(default=None, alias="account_sap")
    associated_account: Optional[str] = Field(default=None, alias="associated_account")
    object_status_id: Optional[uuid.UUID] = Field(default=None, alias="object_status_id")
    subsidiary_id: Optional[uuid.UUID] = Field(default=None, alias="subsidiary_id")
    municipality: Optional[str] = Field(default=None, alias="municipality")
    city:  Optional[str] = Field(default=None, alias="city")
    country_sat_key:  Optional[str] = Field(default=None, alias="country_sat_key")
    regimenfiscal_sat: Optional[str] = Field(default=None, alias="regimenfiscal_sat")
    created_by: str = Field(default=None, alias="created_by")
    updated_by: str = Field(default=None, alias="updated_by")
    created_at: str = Field(default=None, alias="created_at")
    updated_at: str = Field(default=None, alias="updated_at")

    invoice_request: Optional[InvoiceRequest] = Relationship(back_populates="invoice_request_customer")