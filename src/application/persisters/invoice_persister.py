from sqlmodel import Session
from infrastructure.mappers.InvoiceMapper import InvoiceMapper
from domain.aggregates.InvoiceAggregate import InvoiceAggregate
from domain.entities.invoice.invoices import Invoices as InvoiceModel
from domain.entities.invoice.invoice_fix_data import InvoiceFixData as InvoiceFixDataModel
from domain.entities.invoice.invoice_details import InvoiceDetails as InvoiceDetailsModel

class InvoicePersister:
    def __init__(self, session: Session, repositories: dict = None):
        self._session = session
        self.repositories: dict = repositories

    # TODO: Refactorizar función para que sea escalable
    def save(self, aggregate: InvoiceAggregate):
        try:
            invoice_model = InvoiceMapper.to_invoice_model(aggregate.invoice)
            fixed_data_model = InvoiceMapper.to_invoice_fix_data_model(aggregate.fixed_data)
            electronic_postmark = InvoiceMapper.to_invoice_electronic_postmark_model(aggregate.electronic_postmark)
            invoice_classification = InvoiceMapper.to_invoice_classification_model(aggregate.classification)
            self.repositories.get("Invoice").create(invoice_model)
            self._session.flush()
            
            if aggregate.contracts:
                contract_invoice = InvoiceMapper.to_contract_invoice_model(aggregate.contracts)
                self.repositories.get("Contract").create(contract_invoice)
                new_amount  = self.repositories.get("Contract").billed_amount_contract(contract_invoice.contract_id)
                self.repositories.get("Contract").update_paid_billing_amount_contract({
                    "contract_id": contract_invoice.contract_id,
                    "new_amount": new_amount,
                    "created_by": aggregate.invoice.created_by
                })
            if len(aggregate.addendas_headers) > 0:
                registered_addenda_header = InvoiceMapper.to_invoice_addenda_header_model(aggregate.addendas_headers)
                self.repositories.get("Invoice").create(registered_addenda_header)

            for detail_dc in aggregate.details:
                detail_dc.invoice_id = invoice_model.invoice_id
                detail_model = InvoiceMapper.to_invoice_detail_model(detail_dc)
                self.repositories.get("Invoice").create(detail_model)
            
            self.repositories.get("Invoice").create(fixed_data_model)
            self.repositories.get("Invoice").create(invoice_classification)
            self.repositories.get("Invoice").create(electronic_postmark)

        except Exception as e:
            raise e
