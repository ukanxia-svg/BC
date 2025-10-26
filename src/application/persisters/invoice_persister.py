import logging
from sqlmodel import Session
from domain.entities.invoice.flat_fee import FlatFees
from domain.utils.status_enums import FlatFeeStatus
from infrastructure.mappers.invoice_mapper import InvoiceMapper
from domain.aggregates.invoice_aggregate import InvoiceAggregate

logger = logging.getLogger(__name__)
class InvoicePersister:
    def __init__(self, session: Session, repositories: dict = None):
        self._session = session
        self.repositories: dict = repositories

    def save(self, aggregate: InvoiceAggregate):
        """
        Persiste un agregado de factura completo.
        """
        try:
            # Persistir entidades principales
            invoice_model = self._persist_core_invoice_entities(aggregate)
            
            # Persistir entidades relacionadas
            self._persist_contract(aggregate)
            self._persist_addenda_headers(aggregate)
            self._persist_addenda_details(aggregate)
            self._persist_invoice_details(aggregate, invoice_model)
            self._persist_related_cfdis(aggregate)
            self._persist_cuenta_terceros(aggregate)
            self._persist_general_public(aggregate)
            self._persist_flight_plan(aggregate)
            self._persist_flat_fee_invoices(aggregate)
            self._persist_other_income_invoices(aggregate)
            
        except Exception as e:
            logger.error(f"Error persisting invoice: {aggregate.invoice.invoice_id}; {e}")
            raise Exception(f"Error persisting invoice: {e}")

    def _persist_core_invoice_entities(self, aggregate: InvoiceAggregate):
        """Persiste las entidades principales de la factura."""
        invoice_model = InvoiceMapper.to_invoice_model(aggregate.invoice)
        fixed_data_model = InvoiceMapper.to_invoice_fix_data_model(aggregate.fixed_data)
        # electronic_postmark = InvoiceMapper.to_invoice_electronic_postmark_model(aggregate.electronic_postmark)
        invoice_classification = InvoiceMapper.to_invoice_classification_model(aggregate.classification)
        
        self.repositories.get("Invoice").create(invoice_model)
        self._session.flush()
        
        self.repositories.get("Invoice").create(fixed_data_model)
        self.repositories.get("Invoice").create(invoice_classification)
        # self.repositories.get("Invoice").create(electronic_postmark)

        return invoice_model

    def _persist_contract(self, aggregate: InvoiceAggregate):
        """Persiste el contrato si existe en el agregado."""
        if not aggregate.contracts:
            return
            
        contract_invoice = InvoiceMapper.to_contract_invoice_model(aggregate.contracts)
        self.repositories.get("Contract").create(contract_invoice)
        
        new_amount = self.repositories.get("Contract").billed_amount_contract(
            contract_invoice.contract_id
        )
        self.repositories.get("Contract").update_paid_billing_amount_contract({
            "contract_id": contract_invoice.contract_id,
            "new_amount": new_amount,
            "created_by": aggregate.invoice.created_by
        })

    def _persist_addenda_headers(self, aggregate: InvoiceAggregate):
        """Persiste los headers de addenda si existen."""
        if not aggregate.addendas_headers:
            return
            
        for addenda_header in aggregate.addendas_headers:
            registered_addenda_header = InvoiceMapper.to_invoice_addenda_header_model(addenda_header)
            self.repositories.get("Invoice").create(registered_addenda_header)

    def _persist_addenda_details(self, aggregate: InvoiceAggregate):
        """Persiste los detalles de addenda si existen."""
        if not aggregate.addendas_details:
            return
            
        for addenda_detail in aggregate.addendas_details:
            registered_addenda_detail = InvoiceMapper.to_invoice_addenda_detail_model(addenda_detail)
            self.repositories.get("Invoice").create(registered_addenda_detail)

    def _persist_invoice_details(self, aggregate: InvoiceAggregate, invoice_model):
        """Persiste los detalles de la factura."""
        for detail_dc in aggregate.details:
            detail_dc.invoice_id = invoice_model.invoice_id
            detail_model = InvoiceMapper.to_invoice_detail_model(detail_dc)
            self.repositories.get("Invoice").create(detail_model)

    def _persist_related_cfdis(self, aggregate: InvoiceAggregate):
        """Persiste las relaciones CFDI si existen."""
        if not aggregate.related_cfdis:
            return
            
        for cfdi_relationship in aggregate.related_cfdis:
            relationship_model = InvoiceMapper.to_relationship_model(cfdi_relationship)
            self.repositories.get("Invoice").create(relationship_model)

    def _persist_cuenta_terceros(self, aggregate: InvoiceAggregate):
        """Persiste las cuentas de terceros si existen."""
        if not aggregate.invoice_cuenta_terceros:
            return
            
        for cuenta_tercero in aggregate.invoice_cuenta_terceros:
            cuenta_tercero_model = InvoiceMapper.to_invoice_cuenta_terceros_model(cuenta_tercero)
            self.repositories.get("Invoice").create(cuenta_tercero_model)

    def _persist_general_public(self, aggregate: InvoiceAggregate):
        """Persiste los datos de público general si existen."""
        if not aggregate.general_public:
            return
            
        general_public_model = InvoiceMapper.to_invoice_general_public_model(aggregate.general_public)
        self.repositories.get("Invoice").create(general_public_model)

    def _persist_flight_plan(self, aggregate: InvoiceAggregate):
        """Persiste el plan de vuelo si existe."""
        if not aggregate.flight_plan:
            return
            
        flight_plan_model = InvoiceMapper.to_flightPlan_model(aggregate.flight_plan)
        self.repositories.get("Invoice").create(flight_plan_model)
        
    def _persist_flat_fee_invoices(self, aggregate: InvoiceAggregate):
        """Persiste las facturas de tarifa plana si existen."""
        if not aggregate.flat_flees:
            return
        repository = self.repositories.get("Invoice")
        repository.setModel(FlatFees)
        existing_flat_fee = repository.get_by(flat_fee_id=aggregate.flat_flees.flat_fee_id)
        if existing_flat_fee:
            existing_flat_fee.object_status_id = FlatFeeStatus.FACTURADO.value
        
        self.repositories.get("Invoice").create(InvoiceMapper.to_flat_fee_invoice_model(aggregate.flat_flees))
        
    def _persist_other_income_invoices(self, aggregate: InvoiceAggregate):
        """
        Persiste las facturas de otros ingresos si existen.
        También actualiza la bandera is_invoiced = TRUE en other_incomes_details.
        """
        if not aggregate.other_incomes:
            return
        
        other_income_repo = self.repositories.get("OtherIncome")
        
        for other_income in aggregate.other_incomes:
            # 1. Insertar registro en other_income_invoices
            other_income_model = InvoiceMapper.to_other_income_invoice_model(other_income)
            self.repositories.get("Invoice").create(other_income_model)
            
            # 2. Actualizar is_invoiced = TRUE en other_incomes_details
            if other_income.other_income_detail_id:
                try:
                    other_income_repo.update_is_invoiced_by_id(
                        other_income_detail_id=other_income.other_income_detail_id,
                        updated_by=aggregate.invoice.created_by
                    )
                    logger.info(
                        f"is_invoiced actualizado para other_income_detail_id: "
                        f"{other_income.other_income_detail_id}"
                    )
                except Exception as e:
                    logger.error(
                        f"Error actualizando is_invoiced para "
                        f"other_income_detail_id {other_income.other_income_detail_id}: {str(e)}"
                    )
                    raise

