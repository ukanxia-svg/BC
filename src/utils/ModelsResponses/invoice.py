from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING
import uuid

from domain.entities.base_entity import ModelSerialize
from domain.entities.catalogs.cat_metodopago_sat import CatMetodoPagoSat
from domain.entities.catalogs.cat_moneda_sat import CatMonedaSat
from domain.utils.responses import Pagination
from utils.ModelsResponses.company import CompanyOutput
from utils.ModelsResponses.cat_forma_pago import CatFormaPagoOutput
from utils.ModelsResponses.customer import CustomerOutput
from utils.ModelsResponses.invoice_details import InvoiceDetailsOutput
from utils.ModelsResponses.invoice_fixe_data import InvoiceFixedDataOutput
from utils.ModelsResponses.object_status import ObjectStatusOutput
    

class InvoicesOutput(ModelSerialize):
    invoice_id: uuid.UUID
    folio: float|None
    customer_id: uuid.UUID|None
    company_id: uuid.UUID|None
    date_invoice: datetime|None
    iva_amount: str|None
    ieps_amount: str|None
    cost_center: str|None
    exchange_rate: str|None
    total: str|None
    subtotal: str|None|Decimal
    payment_condition: str|None
    cost_center: str|None
    iva_amount_withheld: str|None|Decimal
    observations: str|None
    link_invoices_detail: list[InvoiceDetailsOutput] = []
    link_invoices_fix_data: InvoiceFixedDataOutput = {}
    customer: CustomerOutput = {}
    company: CompanyOutput = {}
    forma_pago: CatFormaPagoOutput|None = None
    cat_moneda_sat: CatMonedaSat|None = None
    metodo_pago: CatMetodoPagoSat|None = None


class InvoiceWithStatus(InvoicesOutput):
    status: str|None