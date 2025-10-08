import logging
from typing import Optional

from infrastructure.utils.notification import get_struct_config_notification
from utils.payment_records_notifications import pending_proof_retention_notification

logger = logging.getLogger(__name__)

def process_pending_proof_retention_notifications(
    data: dict,
    event: str,
    session
) -> bool:
    """
    Process and send pending proof retention notifications.
    
    Args:
        data: Payment record data
        event: Event name/identifier
        session: Database session
        
    Returns:
        True if at least one notification was sent successfully, False otherwise
    """
    notifications = get_struct_config_notification(event, session)
    
    if not notifications:
        logger.warning("No hay notificaciones configuradas para pending proof retention.")
        return False
    
    logger.info(f"Procesando {len(notifications)} configuración(es) de notificación.")
    success_count = 0
    
    for item_notification in notifications:
        if _is_pending_proof_retention_notification(item_notification):
            logger.debug(f"Procesando notificación: {item_notification.get('name')}")
            if _send_notification(data, item_notification, event):
                success_count += 1
    
    logger.info(f"Notificaciones enviadas exitosamente: {success_count}/{len(notifications)}")
    return success_count > 0


def _is_pending_proof_retention_notification(notification: dict) -> bool:
    return notification.get("name") == "payment_record_pending_proof_retention_notification"


def _send_notification(data: dict, notification: dict, event: str) -> bool:
    success = pending_proof_retention_notification(data, notification, event)
    
    if success:
        logger.info("Notificación de constancia de retención pendiente enviada correctamente.")
    else:
        logger.error("Error al enviar notificación de constancia de retención pendiente.")
    
    return success
