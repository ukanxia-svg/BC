import logging
from sqlmodel import Session
from domain.entities.invoice.flat_fee import FlatFees
from domain.utils.status_enums import FlatFeeStatus
from infrastructure.mappers.InvoiceMapper import InvoiceMapper
from domain.aggregates.InvoiceAggregate import InvoiceAggregate
from domain.entities.invoice.invoices import Invoices as InvoiceModel
from domain.entities.invoice.invoice_fix_data import InvoiceFixData as InvoiceFixDataModel
from domain.entities.invoice.invoice_details import InvoiceDetails as InvoiceDetailsModel

logger = logging.getLogger(__name__)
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
                for addenda_header in aggregate.addendas_headers:
                    registered_addenda_header = InvoiceMapper.to_invoice_addenda_header_model(addenda_header)
                    self.repositories.get("Invoice").create(registered_addenda_header)
                    
            if len(aggregate.addendas_details) > 0:
                for addenda_detail in aggregate.addendas_details:
                    registered_addenda_detail = InvoiceMapper.to_invoice_addenda_detail_model(addenda_detail)
                    self.repositories.get("Invoice").create(registered_addenda_detail)

            for detail_dc in aggregate.details:
                detail_dc.invoice_id = invoice_model.invoice_id
                detail_model = InvoiceMapper.to_invoice_detail_model(detail_dc)
                self.repositories.get("Invoice").create(detail_model)
            
            if len(aggregate.related_cfdis) > 0:
                for cfdi_relationship in aggregate.related_cfdis:
                    self.repositories.get("Invoice").create(InvoiceMapper.to_relationship_model(cfdi_relationship))
            
            if len(aggregate.other_incomes) > 0:
                for other_income in aggregate.other_incomes:
                    self.repositories.get("Invoice").create(InvoiceMapper.to_othe_income_invoice_model(other_income))
                    
                    other_income_detail_ids = list(set([oi.other_income_detail_id for oi in aggregate.other_incomes]))
                    other_income_repo = self.repositories.get("OtherIncome")
                    for detail_id in other_income_detail_ids:
                        other_income_repo.update_is_invoiced_by_id(
                            other_income_detail_id=detail_id,
                            updated_by=aggregate.invoice.created_by
        )
                    
            if len (aggregate.invoice_cuenta_terceros) > 0:
                for cuenta_tercero in aggregate.invoice_cuenta_terceros:
                    cuenta_tercero_model = InvoiceMapper.to_invoice_cuenta_terceros_model(cuenta_tercero)
                    self.repositories.get("Invoice").create(cuenta_tercero_model)
                    
            if aggregate.flat_flees:
                repository = self.repositories.get("Invoice")
                repository.setModel(FlatFees)
                existing_flat_fee = repository.get_by(flat_fee_id=aggregate.flat_flees.flat_fee_id)
                if existing_flat_fee:
                    existing_flat_fee.object_status_id = FlatFeeStatus.FACTURADO.value
                self.repositories.get("Invoice").create(InvoiceMapper.to_flat_fee_invoice_model(aggregate.flat_flees))

            if aggregate.general_public:
                self.repositories.get("Invoice").create(InvoiceMapper.to_invoice_general_public_model(aggregate.general_public))

            if aggregate.flight_plan:
                self.repositories.get("Invoice").create(InvoiceMapper.to_flightPlan_model(aggregate.flight_plan))
            
            self.repositories.get("Invoice").create(fixed_data_model)
            self.repositories.get("Invoice").create(invoice_classification)
            self.repositories.get("Invoice").create(electronic_postmark)

        except Exception as e:
            logger.error(f"Error persisting invoice: {aggregate.invoice.invoice_id}; {e}")
            raise Exception(f"Error persisting invoice: {e}")
