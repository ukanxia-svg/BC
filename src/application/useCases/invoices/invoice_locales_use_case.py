


import logging
from sqlmodel import select
from domain.entities.invoice.flat_fee import FlatFeeInvoices, FlatFees
from domain.entities.invoice.other_income import OtherIncomeInvoice
from domain.entities.other_income.other_incomes_details import OtherIncomeDetail
from domain.entities.other_income.other_incomes import OtherIncome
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
            flat_fee_invoice_repository = FlatFeeRepository(self.session_manager.session)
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
    
    def release_other_income_relation(self, invoice_uuid: str, user_email: str):
        """
        Libera la relación de la factura con otros ingresos cuando se cancela una factura tipo OTROS INGRESOS
        
        Args:
            invoice_uuid (str): UUID de la factura que se está cancelando
            user_email (str): Email del usuario que realiza la operación
        """
        try:
            # 1. Obtener la relación de la factura con otros ingresos
            query = select(OtherIncomeInvoice).where(
                OtherIncomeInvoice.invoice_id == invoice_uuid
            )
            relations = self.session_manager.session.exec(query).all()
            
            if not relations:
                logger.info(f"No se encontró relación con otros ingresos para la factura: {invoice_uuid}")
                return
            
            for relation in relations:
                # 2. Actualizar el estatus de la relación a INACTIVO
                relation.object_status_id = Generico.INACTIVO.value
                self.session_manager.session.add(relation)
                
                # 3. Buscar el other_income_id y actualizar is_invoice = FALSE
                detail_query = select(OtherIncomeDetail.other_income_id).where(
                    OtherIncomeDetail.other_income_detail_id == relation.other_income_detail_id
                )
                other_income_id = self.session_manager.session.exec(detail_query).first()
                
                if other_income_id:
                    other_income_query = select(OtherIncome).where(
                        OtherIncome.other_income_id == other_income_id
                    )
                    other_income = self.session_manager.session.exec(other_income_query).first()
                    
                    if other_income:
                        other_income.is_invoice = False
                        self.session_manager.session.add(other_income)
                        logger.info(f"Other income {other_income.other_income_id} liberado (is_invoice = FALSE)")
            
            logger.info(f"Relación otros ingresos liberada exitosamente para factura: {invoice_uuid}")
            
        except Exception as e:
            logger.error(f"Error al liberar relación con otros ingresos para factura {invoice_uuid}: {e}", 
                        exc_info=True, stack_info=True)
            raise e