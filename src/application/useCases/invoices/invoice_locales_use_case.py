


import logging
from domain.entities.invoice.flat_fee import FlatFees
from domain.entities.invoice.flat_fee_invoices import FlatFeeInvoices
from domain.utils.status_enums import FlatFeeStatus, Generico
from infrastructure.repositories.Invoices.flat_fee_repository import FlatFeeRepository
logger = logging.getLogger(__name__)

class InvoiceLocalesUseCase:
    def __init__(self, repositories: dict):
        self.repositories = repositories
        self.session_manager = repositories.get('session_manager')

    def release_flat_fee_relation(self, invoice_uuid: str, user_email: str):
        """
        Libera la relación de la factura con la iguala cuando se cancela una factura tipo IGUALA
        
        Args:
            invoice_uuid (str): UUID de la factura que se está cancelando
            user_email (str): Email del usuario que realiza la operación
        """
        try:
            # 1. Obtener la relación de la factura con la iguala
            flat_fee_invoice_repository = FlatFeeRepository(self.session_manager)
            flat_fee_invoice_repository.setModel(FlatFeeInvoices)
            flat_fee_invoice = flat_fee_invoice_repository.get_by_invoice_id(invoice_uuid)
            
            if not flat_fee_invoice:
                logger.info(f"No se encontró relación con iguala para la factura: {invoice_uuid}")
                return
            
            # 2. Actualizar el estatus de la relación factura-iguala a INACTIVO
            flat_fee_invoice_repository.change_status(flat_fee_invoice.flat_fee_id, Generico.INACTIVO.value)
            
            # 3. Obtener la iguala relacionada y actualizarla a ACTIVO
            flat_fee_invoice_repository.setModel(FlatFees)
            flat_fee = flat_fee_invoice_repository.get_by(flat_fee_id=flat_fee_invoice.flat_fee_id)
            
            if flat_fee:
                flat_fee_invoice_repository.change_status(flat_fee_invoice.flat_fee_id, FlatFeeStatus.ACTIVO.value)
                logger.info(f"Iguala {flat_fee.flat_fee_id} liberada y marcada como ACTIVO")
            
            logger.info(f"Relación iguala liberada exitosamente para factura: {invoice_uuid}")
            
        except Exception as e:
            logger.error(f"Error al liberar relación con iguala para factura {invoice_uuid}: {e}", 
                        exc_info=True, stack_info=True)
            raise e