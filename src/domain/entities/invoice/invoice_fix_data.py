from typing import TYPE_CHECKING, Optional, List
from ..base_entity import ModelBase
from sqlmodel import Field, Relationship
import uuid
from domain.utils.constants import SCHEMA_BILLING

if TYPE_CHECKING:
    from src.domain.entities.invoice.invoices import Invoices
    from src.domain.entities.catalogs.cat_usocfdi_sat import CatUsocfdiSat
    from src.domain.entities.catalogs.cat_regimenfiscal_sat import CatRegimenfiscalSat

class InvoiceFixData(ModelBase, table=True):
    __tablename__ = "invoice_fixed_data"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    invoice_fixed_data_id : uuid.UUID = Field(primary_key=True, default=None)
    cat_regimenfiscal_sat_id : uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.cat_regimenfiscal_sat.cat_regimenfiscal_sat_id")
    short_name : str = Field(default=None)
    invoice_id : uuid.UUID = Field(default=None, foreign_key=f"{SCHEMA_BILLING}.invoices.invoice_id")
    customer_id : uuid.UUID = Field(default=None)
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
    outdoor_number : str = Field(default=None)
    indoor_number : str = Field(default=None)
    country : str = Field(default=None)
    cie_sap : str = Field(default=None)
    customer_name_id : uuid.UUID = Field(default=None)
    customer_address_id : uuid.UUID = Field(default=None)
    object_status_id : uuid.UUID = Field(default=None)
    created_by: str = Field(default=None)
    updated_by: str = Field(default=None)
        
    invoice_fix_data : List["Invoices"] = Relationship(back_populates = "link_invoices_fix_data")
    uso_cfdi : List["CatUsocfdiSat"] = Relationship(back_populates = "link_uso_cfdi")
    invoice_regimen_fiscal : List["CatRegimenfiscalSat"] = Relationship(back_populates = "link_invoice_regimen_fiscal")
    
    