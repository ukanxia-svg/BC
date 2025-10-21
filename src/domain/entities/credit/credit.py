import uuid
import datetime
from datetime import date
from typing import Optional
from sqlmodel import Field, Relationship
from domain.utils.constants import SCHEMA_BILLING
from typing import List
from ..base_entity import ModelBase


class CfdisRelationship(ModelBase, table=True):
    __tablename__ = "cfdis_relationship"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "cfdi_relationship_id"
    cfdi_relationship_id: Optional[uuid.UUID] = Field(primary_key=True, default=None)
    document_id: Optional[uuid.UUID] = Field(default=None)
    related_document_id: Optional[uuid.UUID] = Field(default=None)
    cat_document_type_id: Optional[uuid.UUID] = Field(default=None)
    date: Optional[datetime.datetime] = Field(default=None)
    cat_tiporelacion_sat_id: Optional[uuid.UUID] = Field(default=None)
    object_status_id: Optional[uuid.UUID] = Field(default=None)
    is_cancellation: Optional[bool] = Field(default=False)
    

class CreditNoteInvoice(ModelBase, table=True):
    __tablename__ = "credit_note_invoice"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key__ = "credit_note_invoice_id"
    credit_note_invoice_id: uuid.UUID = Field(primary_key=True, default=None)
    credit_note_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.credit_note.credit_note_id"
    )
    invoice_id: uuid.UUID = Field(default=None)
    subtotal_related: float = Field(default=None)
    tax_related: float = Field(default=None)
    total_related: float = Field(default=None)
    external_id: str = Field(default=None)
    cat_document_type_id: uuid.UUID = Field(default=None)
    document_id: uuid.UUID = Field(default=None)
    receivable_class_id: uuid.UUID = Field(default=None)
    application_date: Optional[date] = Field(default=None)
    exchange_rate: Optional[str] = Field(default=None)

class CreditNoteFixedData(ModelBase, table=True):
    __tablename__ = "credit_note_fixed_data"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "credit_note_fixed_data_id"
    credit_note_fixed_data_id: uuid.UUID = Field(primary_key=True, default=None)
    credit_note_id: Optional[uuid.UUID] = Field(default=None)
    customer_id: Optional[uuid.UUID] = Field(default=None)
    cat_regimenfiscal_sat_id: Optional[uuid.UUID] = Field(default=None)
    short_name: Optional[str] = Field(default=None)
    cat_usocfdi_sat_id: Optional[uuid.UUID] = Field(default=None)
    customer_name_id: Optional[uuid.UUID] = Field(default=None)
    customer_address_id: Optional[uuid.UUID] = Field(default=None)
    rfc: Optional[str] = Field(default=None)
    name: Optional[str] = Field(default=None)
    locality: Optional[str] = Field(default=None)
    borough: Optional[str] = Field(default=None)
    state: Optional[str] = Field(default=None)
    street: Optional[str] = Field(default=None)
    neighborhood: Optional[str] = Field(default=None)
    usocfdi_sat: Optional[str] = Field(default=None)
    domicilio: Optional[str] = Field(default=None)
    zip_code: Optional[str] = Field(default=None)
    outdoor_number: Optional[str] = Field(default=None)
    indoor_number: Optional[str] = Field(default=None)
    country: Optional[str] = Field(default=None)
    cie_sap: Optional[str] = Field(default=None)
    formatted_folio: Optional[str] = Field(default=None)
    customer_integration_id: Optional[uuid.UUID] = Field(default=None)
    date_sent_cancel: Optional[date] = Field(default=None)


class CreditNoteDetail(ModelBase, table=True):
    __tablename__ = "credit_note_detail"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "credit_note_detail_id"
    credit_note_detail_id: uuid.UUID = Field(primary_key=True, default=None)
    credit_note_id: Optional[uuid.UUID] = Field(
        default=None,
        foreign_key=f"{SCHEMA_BILLING}.credit_note.credit_note_id",
    )
    quantity: Optional[int] = Field(default=None)
    unit_price: Optional[float] = Field(default=None)
    subtotal: Optional[float] = Field(default=None)
    discount: Optional[float] = Field(default=None)
    iva_amount: Optional[float] = Field(default=None)
    ieps_amount: Optional[float] = Field(default=None)
    iva_amount_withheld: Optional[float] = Field(default=None)
    ieps_cat_taxes_id: Optional[uuid.UUID] = Field(default=None)
    withheld_iva_cat_taxes_id: Optional[uuid.UUID] = Field(default=None)
    total: Optional[float] = Field(default=None)
    description: Optional[str] = Field(default=None)
    cat_claveunidad_sat_id: Optional[uuid.UUID] = Field(default=None)
    cat_producto_servicio_id: Optional[uuid.UUID] = Field(default=None)


class CreditNote(ModelBase, table=True):
    __tablename__ = "credit_note"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "credit_note_id"
    credit_note_id: uuid.UUID = Field(primary_key=True, default=None)
    customer_id: Optional[uuid.UUID] = Field(default=None)
    company_id: Optional[uuid.UUID] = Field(default=None)
    cat_tiporelacion_sat_id: Optional[uuid.UUID] = Field(
        default=None,
        foreign_key=f"{SCHEMA_BILLING}.cat_tiporelacion_sat.cat_tiporelacion_sat_id",
    )
    subsidiary_id: Optional[uuid.UUID] = Field(default=None)
    object_status_id: Optional[uuid.UUID] = Field(default=None)
    cost_center: Optional[str] = Field(default=None)
    cost_center_description: Optional[str] = Field(default=None)
    subject_id: Optional[uuid.UUID] = Field(
        default=None,
        foreign_key=f"{SCHEMA_BILLING}.subjects.subject_id",
    )
    number: Optional[int] = Field(default=None)
    credit_note_date: Optional[datetime.datetime] = Field(default=None)
    subtotal: Optional[float] = Field(default=None)
    amount_retained: Optional[float] = Field(default=None)
    type_retained: Optional[str] = Field(default=None)
    iva_amount: Optional[float] = Field(default=None)
    ieps_amount: Optional[float] = Field(default=None)
    iva_amount_withheld: Optional[float] = Field(default=None)
    iva_cat_taxes_id: Optional[uuid.UUID] = Field(default=None)
    total: Optional[int] = Field(default=None)
    moneda_sat_id: Optional[uuid.UUID] = Field(default=None)
    comments: Optional[str] = Field(default=None)
    antiquity_days: Optional[str] = Field(default=None)
    exchange_rate: Optional[float] = Field(default=None)
    cancel_date: Optional[datetime.datetime] = Field(default=None)
    cancel_user: Optional[str] = Field(default=None)
    cancel_comments: Optional[str] = Field(default=None)
    cat_document_type_id: Optional[uuid.UUID] = Field(default=None)
    cat_metodopago_sat_id: Optional[uuid.UUID] = Field(
        default=None,
        foreign_key=f"{SCHEMA_BILLING}.cat_metodopago_sat.cat_metodopago_sat_id",
    )
    cat_formapago_sat_id: Optional[uuid.UUID] = Field(
        default=None,
        foreign_key=f"{SCHEMA_BILLING}.cat_formapago_sat.cat_formapago_sat_id",
    )
    generation_reason_file_path_bucket: Optional[str] = Field(default=None)
    cat_serie_id: uuid.UUID = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.cat_series.cat_serie_id"
    )
    credit_note_fixed_data: Optional[CreditNoteFixedData] = Relationship(
        link_model=CreditNoteFixedData, sa_relationship=["credit_note_id"]
    )
    credit_note_details: Optional[List["CreditNoteDetail"]] = Relationship(
        link_model=CreditNoteDetail, sa_relationship=["credit_note_id"]
    )
    credit_note_invoices: Optional[List["CreditNoteInvoice"]] = Relationship(
        link_model=CreditNoteInvoice, sa_relationship=["credit_note_id"]
    )
    cat_motivocancelacion_sat_id: Optional[uuid.UUID] = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.cat_motivocancelacion_sat.cat_motivocancelacion_sat_id"
    )
    cancellation_user: Optional[str] = Field(default=None)
    date_cancel: Optional[date] = Field(default=None)
    cancellation_reason: Optional[str] = Field(default=None)
    cat_reasons_cancellation_id: Optional[uuid.UUID] = Field(
        default=None, foreign_key=f"{SCHEMA_BILLING}.cat_reasons_cancellation.cat_reasons_cancellation_id"
    )
    reason_cancellation_forced: Optional[str] = Field(default=None)
    balance: str = Field(default='0')
    external_id: str = Field(default=None)
    receivable_class_id: Optional[uuid.UUID] = Field(default=None)
    date_maturity: Optional[date] = Field(default=None)


class CatGenerationReason(ModelBase, table=True):
    __tablename__ = "cat_generation_reason"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    __primary_key_name__ = "cat_generation_reason_id"
    cat_generation_reason_id: uuid.UUID = Field(primary_key=True, default=None)
    name: Optional[str] = Field(default=None)
    long_name: Optional[str] = Field(default=None)
    short_name: Optional[str] = Field(default=None)
