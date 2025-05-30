from datetime import date
from typing import TYPE_CHECKING, List, Optional



from ..base_entity import ModelBase
from sqlmodel import Field, Relationship
import uuid
from domain.utils.constants import SCHEMA_BILLING

if TYPE_CHECKING:
    from src.domain.entities.invoice.invoices import Invoices
    from domain.entities.catalogs.cat_regimenfiscal_sat import CatRegimenfiscalSat
    from domain.entities.customers.customer_address import CustomerAddress
    from domain.entities.customers.customer_names import CustomerNames

class InvoiceFixData(ModelBase, table=True):
    __tablename__ = "invoice_fixed_data"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    invoice_fixed_data_id : uuid.UUID = Field(primary_key=True, default=None)
    cat_regimenfiscal_sat_id : uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.cat_regimenfiscal_sat.cat_regimenfiscal_sat_id")
    short_name : str = Field(default=None)
    invoice_id : uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.invoices.invoice_id")
    customer_id : uuid.UUID = Field(default=None,  foreign_key=f"{SCHEMA_BILLING}.customers.customer_id")
    cat_usocfdi_sat_id : uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.cat_usocfdi_sat.cat_usocfdi_sat_id")
    rfc : str = Field(default=None)
    name : str = Field(default=None)
    locality : str = Field(default=None)
    borough : str = Field(default=None)
    state : str = Field(default=None)
    street : str = Field(default=None)
    neighborhood : str = Field(default=None)
    usocfdi_sat : str = Field(default=None)
    domicilio : str = Field(default=None)
    cp : str = Field(default=None)
    outdoor_number : str = Field(default='')
    indoor_number : str = Field(default='')
    country : str = Field(default=None)
    cie_sap : str = Field(default="")
    customer_name_id : uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.customer_names.customer_name_id")
    customer_address_id : uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.customers_address.customer_address_id")
    formatted_folio: str = Field(default=None)
    country_sat_key: str = Field(default=None)
    customer_integration_id: uuid.UUID = Field(default=None)
    date_sent_cancel: Optional[date] = Field(default=None)
    
    invoice_fix_data : "Invoices" = Relationship(back_populates = "link_invoices_fix_data")
    regimen_fiscal : "CatRegimenfiscalSat" = Relationship(back_populates = "link_regimen_fiscales")
    customer_address: "CustomerAddress" = Relationship(back_populates = "link_customer_address")
    customer_names: "CustomerNames" = Relationship(back_populates = "link_customer_names")
