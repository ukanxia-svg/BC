from dataclasses import asdict
from domain.entities.Other_Income.other_income_invoices import OtherIncomeInvoice
from domain.entities.addendas.addendas import RegistersAddendasDetails, RegistersAddendasHeaders
from domain.entities.credit.credit import CfdisRelationship
from domain.entities.invoice.electronic_postmark import ElectronicPostmark
from domain.entities.invoice.flat_fee_invoices import FlatFeeInvoices
from domain.entities.invoice.flight_plan import FlightPlan
from domain.entities.invoice.general_public import GeneralPublic
from domain.entities.invoice.invoice_classification import InvoiceClassification
from domain.entities.invoice.invoice_cuenta_terceros import InvoiceCuentaTerceros
from domain.entities.invoice.invoices import Invoices as InvoiceModel
from domain.entities.invoice.invoice_fix_data import InvoiceFixData as InvoiceFixDataModel
from domain.entities.invoice.invoice_details import InvoiceDetails as InvoiceDetailsModel
from domain.entities.invoice.contract_invoice import ContractInvoice

class InvoiceMapper:
    @staticmethod
    def to_invoice_model(invoice_dataclass):
        return InvoiceModel(**asdict(invoice_dataclass))

    @staticmethod
    def to_invoice_fix_data_model(fixed_data_dataclass):
        return InvoiceFixDataModel(**asdict(fixed_data_dataclass))

    @staticmethod
    def to_invoice_detail_model(detail_dataclass):
        return InvoiceDetailsModel(**asdict(detail_dataclass))
    
    @staticmethod
    def to_invoice_classification_model(classification_dataclass):
        return InvoiceClassification(**asdict(classification_dataclass))
    
    @staticmethod
    def to_invoice_general_public_model(general_public_dataclass):
        return GeneralPublic(**asdict(general_public_dataclass))
    
    @staticmethod
    def to_invoice_addenda_header_model(addenda_dataclass):
        return RegistersAddendasHeaders(**asdict(addenda_dataclass))
    
    @staticmethod
    def to_invoice_addenda_detail_model(addenda_dataclass):
        return RegistersAddendasDetails(**asdict(addenda_dataclass))
    
    @staticmethod
    def to_invoice_cuenta_terceros_model(cuenta_terceros_dataclass):
        return InvoiceCuentaTerceros(**asdict(cuenta_terceros_dataclass))
    
    @staticmethod
    def to_invoice_electronic_postmark_model(electronic_postmark_dataclass):
        return ElectronicPostmark(**asdict(electronic_postmark_dataclass))
    
    @staticmethod
    def to_contract_invoice_model(contract_invoice_dataclass):
        return ContractInvoice(**asdict(contract_invoice_dataclass))
    
    @staticmethod
    def to_relationship_model(relationship_dataclass):
        return CfdisRelationship(**asdict(relationship_dataclass))
    
    @staticmethod
    def to_flightPlan_model(flight_plan_dataclass):
        return FlightPlan(**asdict(flight_plan_dataclass))
    
    @staticmethod
    def to_flat_fee_invoice_model(flat_flee_dataclass):
        return FlatFeeInvoices(**asdict(flat_flee_dataclass))
    
    @staticmethod
    def to_othe_income_invoice_model(other_incomes):
        return OtherIncomeInvoice(**asdict(other_incomes))