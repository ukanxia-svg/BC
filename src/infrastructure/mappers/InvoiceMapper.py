from dataclasses import asdict
from domain.entities.invoice.invoices import Invoices as InvoiceModel
from domain.entities.invoice.invoice_fix_data import InvoiceFixData as InvoiceFixDataModel
from domain.entities.invoice.invoice_details import InvoiceDetails as InvoiceDetailsModel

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
