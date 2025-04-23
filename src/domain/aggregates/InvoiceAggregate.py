from dataclasses import dataclass
from typing import List, Optional

from domain.entities2.Invoices.ContractInvoiceEntity import ContractInvoice
from domain.entities2.Invoices.GeneralPublicEntity import GeneralPublic
from domain.entities2.Invoices.InvoiceClassificationEntity import InvoiceClassification
from domain.entities2.Invoices.InvoiceDetailsEntity import InvoiceDetails
from domain.entities2.Invoices.InvoiceEntity import Invoices
from domain.entities2.Invoices.InvoiceFixedDataEntity import InvoiceFixData

@dataclass
class InvoiceAggregate:
    invoice: Invoices
    fixed_data: InvoiceFixData
    details: List[InvoiceDetails]
    totals: dict
    classification: InvoiceClassification
    general_public: Optional[GeneralPublic] = None
    contracts: Optional[ContractInvoice] = None
    related_cfdis: Optional[list] = None
    addendas: Optional[list] = None
    tracking: Optional[dict] = None
    flatfleet: Optional[dict] = None
