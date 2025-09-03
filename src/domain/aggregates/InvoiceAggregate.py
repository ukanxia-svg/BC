from dataclasses import dataclass, field
from decimal import Decimal
from typing import List, Optional

from application.services.orchestrators.taxes.RetainedTaxCalculator import RetainedTaxCalculator
from domain.entities2.Invoices.AddendasEntity import RegistersAddendasHeaders, RegistersAddendasDetails
from domain.entities2.Invoices.CFDIRelationshipEntity import CfdisRelationship
from domain.entities2.Invoices.ContractInvoiceEntity import ContractInvoice
from domain.entities2.Invoices.ElectronicPostmarkEntity import ElectronicPostmark
from domain.entities2.Invoices.FlatFeeInvoicesEntity import FlatFeeInvoicesEntity
from domain.entities2.Invoices.FlightPlanEntity import FlightPlan
from domain.entities2.Invoices.GeneralPublicEntity import GeneralPublic
from domain.entities2.Invoices.InvoiceClassificationEntity import InvoiceClassification
from domain.entities2.Invoices.InvoiceCuentaTercerosEntity import InvoiceCuentaTerceros
from domain.entities2.Invoices.InvoiceDetailsEntity import InvoiceDetails
from domain.entities2.Invoices.InvoiceEntity import Invoices
from domain.entities2.Invoices.InvoiceFixedDataEntity import InvoiceFixData
from domain.entities2.Invoices.OtherIncomesEntity import OtherIncomeInvoice
from domain.entities2.Invoices.XmlEntity import XmlEntity

@dataclass
class InvoiceAggregate:
    invoice: Invoices
    fixed_data: InvoiceFixData
    details: List[InvoiceDetails]
    classification: InvoiceClassification
    electronic_postmark: ElectronicPostmark
    addendas_headers: List[RegistersAddendasHeaders] = field(default_factory=list)
    addendas_details: List[RegistersAddendasDetails] = field(default_factory=list)
    related_cfdis: List[CfdisRelationship] = field(default_factory=list)
    flight_plan: FlightPlan = field(default_factory=dict)
    contracts: ContractInvoice = field(default_factory=dict)
    invoice_cuenta_terceros: list[InvoiceCuentaTerceros] = field(default_factory=list)
    other_incomes: List[OtherIncomeInvoice] = field(default_factory=list)
    general_public: Optional[GeneralPublic] = None
    xml: Optional[XmlEntity] = None
    flat_flees: Optional[FlatFeeInvoicesEntity] = None
    data: Optional[dict] = None
    
    def calculate_invoice_total(self):
        total = sum(Decimal(d.total or "0.00") for d in self.details)
        self.invoice.balance = str(total.quantize(Decimal("0.01")))
        self.invoice.total = str(total.quantize(Decimal("0.01")))
        
    def calculate_invoice_subtotal(self):
        subtotal = sum(Decimal(d.subtotal or "0.00") for d in self.details)
        self.invoice.subtotal = str(subtotal.quantize(Decimal("0.01")))
        
    def calculate_invoice_iva(self):
        iva = sum(Decimal(d.iva_amount or "0.00") for d in self.details)
        self.invoice.iva_amount = str(iva.quantize(Decimal("0.01")))
        
    def calculate_invoice_discount(self):
        discount = sum(Decimal(d.discount or "0.00") for d in self.details)
        self.invoice.discount = str(discount.quantize(Decimal("0.01")))
        
    def calculate_invoice_local_tax_withheld(self):
        local_tax_withheld = sum(Decimal(d.local_tax_withheld or "0.00") for d in self.details)
        self.invoice.amount_retained = str(local_tax_withheld.quantize(Decimal("0.01")))
        
    def calculate_invoice_ieps(self):
        ieps = sum(Decimal(d.ieps_amount or "0.00") for d in self.details)
        self.invoice.ieps_amount = str(ieps.quantize(Decimal("0.01")))
        
    def calculate_invoice_withheld(self):
        retained = sum(Decimal(d.iva_amount_withheld or "0.00") for d in self.details)
        self.invoice.iva_amount_withheld = str(retained.quantize(Decimal("0.01")))
        
    def calculate_amount_retained(self):
        return RetainedTaxCalculator.calculate(
            amount_retained=self.invoice.retained_fee,
            type_retained=self.invoice.type_retained,
            subtotal=self.invoice.subtotal
        )