from typing import TYPE_CHECKING, Optional, List

from domain.utils.constants import SCHEMA_BILLING
from ..base_entity import ModelBase
from sqlmodel import Field, Relationship
import uuid

if TYPE_CHECKING:
    from src.domain.entities.invoice.invoice_details import InvoiceDetails
    from src.domain.entities.invoice.general_public import GeneralPublic
    from src.domain.entities.invoice.invoice_fix_data import InvoiceFixData
    from src.domain.entities.invoice.invoice_classification import InvoiceClassification
    from src.domain.entities.catalogs.cat_moneda_sat import CatMonedaSat
    from src.domain.entities.catalogs.cat_formapago_sat import CatFormaPagoSat
    from src.domain.entities.catalogs.cat_metodopago_sat import CatMetodoPagoSat
    from src.domain.entities.catalogs.cat_taxes import CatTaxes
    from src.domain.entities.invoice.flight_plan import FlightPlan


class Invoices(ModelBase, table=True):
    __tablename__ = "invoices"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    invoice_id : uuid.UUID = Field(primary_key=True, default=None)
    folio : str = Field(default=None)
    customer_id : uuid.UUID = Field(default=None)
    object_status_id : uuid.UUID = Field(default=None)
    company_id : uuid.UUID = Field(default=None)
    subsidiary_id : uuid.UUID = Field(default=None)
    product_id : uuid.UUID = Field(default=None)
    date_invoice : str = Field(default=None)
    date_create : str = Field(default=None)
    date_upgrade : str = Field(default=None)
    subtotal : str = Field(default=None)
    total : str = Field(default=None)
    iva_amount : str = Field(default=None)
    ieps_amount : str = Field(default=None)
    iva_amount_withheld : str = Field(default=None)
    
    
    iva_cat_taxes_id : uuid.UUID = Field(default=None, foreign_key="BILLING-COLLECT.cat_taxes.cat_tax_id")
    ieps_cat_taxes_id : uuid.UUID = Field(default=None, foreign_key="BILLING-COLLECT.cat_taxes.cat_tax_id")
    withheld_iva_cat_taxes_id : uuid.UUID = Field(default=None, foreign_key="BILLING-COLLECT.cat_taxes.cat_tax_id")


    cat_metodopago_sat_id : uuid.UUID = Field(default=None, foreign_key="BILLING-COLLECT.cat_metodopago_sat.cat_metodopago_sat_id")
    cat_formapago_sat_id : uuid.UUID = Field(default=None, foreign_key="BILLING-COLLECT.cat_formapago_sat.cat_formapago_sat_id")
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

    link_invoices_detail : List["InvoiceDetails"] = Relationship(back_populates="invoice_data_detail")
    link_invoices_general_public : List["GeneralPublic"] = Relationship(back_populates="invoice_general_public")
    link_invoices_fix_data : List["InvoiceFixData"] = Relationship(back_populates="invoice_fix_data")
    link_invoices_clasification : List["InvoiceClassification"] = Relationship(back_populates="invoice_classification")

    link_invoices_flight_plan: List["FlightPlan"] = Relationship(back_populates="invoice_data_flight_plan")

    link_moneda_sat : List["CatMonedaSat"] = Relationship(back_populates="invoice_moneda_sat")
    link_forma_pago : List["CatFormaPagoSat"] = Relationship(back_populates="invoice_forma_pago")
    link_metodo_pago : List["CatMetodoPagoSat"] = Relationship(back_populates="invoice_metodo_pago")
    