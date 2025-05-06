from dataclasses import dataclass
from decimal import Decimal
from typing import List, Optional

from domain.entities2.Invoices.ContractInvoiceEntity import ContractInvoice
from domain.entities2.Invoices.GeneralPublicEntity import GeneralPublic
from domain.entities2.Invoices.InvoiceClassificationEntity import InvoiceClassification
from domain.entities2.Invoices.InvoiceDetailsEntity import InvoiceDetails
from domain.entities2.Invoices.InvoiceEntity import Invoices
from domain.entities2.Invoices.InvoiceFixedDataEntity import InvoiceFixData
from domain.entities2.Invoices.XmlEntity import XmlEntity

@dataclass
class InvoiceAggregate:
    invoice: Invoices
    fixed_data: InvoiceFixData
    details: List[InvoiceDetails]
    classification: InvoiceClassification 
    general_public: Optional[GeneralPublic] = None
    contracts: Optional[ContractInvoice] = None
    related_cfdis: Optional[list] = None
    addendas: Optional[list] = None
    flatfleet: Optional[dict] = None
    xml: Optional[XmlEntity] = None
    data: dict = None
    
    def calculate_invoice_total(self):
        total = sum(Decimal(d.total or "0.00") for d in self.details)
        self.invoice.total = str(total.quantize(Decimal("0.01")))
        
    def calculate_invoice_subtotal(self):
        subtotal = sum(Decimal(d.subtotal or "0.00") for d in self.details)
        self.invoice.subtotal = str(subtotal.quantize(Decimal("0.01")))
        
    def calculate_invoice_iva(self):
        iva = sum(Decimal(d.iva_amount or "0.00") for d in self.details)
        self.invoice.iva_amount = str(iva.quantize(Decimal("0.01")))