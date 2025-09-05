import logging
from typing import Optional
from uuid import UUID
from sqlmodel import Session
from domain.entities.invoice.flat_fee import FlatFees
from domain.repositories.GeneralRepository.GeneralRepository import GeneralRepository

logger = logging.getLogger(__name__)

class FlatFeeRepository(GeneralRepository):
    def __init__(self, session: Session):
        super().__init__(session)
        self.session = session
        
        
    def get_by_invoice_id(self, invoice_uuid: str) -> Optional[FlatFees]:
        """Obtiene una flat fee por el UUID de la factura"""
        try:
            flat_fee = self.get_by(invoice_id=invoice_uuid)
            if flat_fee:
                logger.info(f"Flat fee found for invoice_id: {invoice_uuid}")
                return flat_fee
            else:
                logger.warning(f"No flat fee found for invoice_id: {invoice_uuid}")
                return None
        except Exception as e:
            logger.error(f"Error getting flat fee by invoice_id {invoice_uuid}: {e}")
            raise

    def change_status(self, flat_fee_id: UUID, new_status: UUID) -> Optional[FlatFees]:
        """Cambia el status de una flat fee específica"""
        try:
            # Buscar la flat fee
            flat_fee = self.get_by(flat_fee_id=flat_fee_id)
            
            if flat_fee:
                # Actualizar el status
                flat_fee.object_status_id = new_status
                self.session.add(flat_fee)
                logger.info(f"Status updated for flat_fee_id: {flat_fee_id}")
                return flat_fee
            else:
                logger.warning(f"Flat fee not found: {flat_fee_id}")
                return None
                
        except Exception as e:
            logger.error(f"Error changing status for flat_fee_id {flat_fee_id}: {e}")
            raise