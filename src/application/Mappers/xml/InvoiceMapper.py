from domain.entities2.Invoices.InvoiceEntity import Invoices
from domain.entities.invoice.invoices import Invoices as InvoiceModel
class InvoiceMapper:
    @staticmethod
    def to_model(entity: Invoices) -> InvoiceModel:
        return InvoiceModel(**entity.__dict__)

    @staticmethod
    def to_entity(model: InvoiceModel) -> Invoices:
        return Invoices(**model.model_dump())
