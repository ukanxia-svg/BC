import logging

from application.events_manager import DOMAIN_EVENTS

logger = logging.getLogger(__name__)

def refresh_domain_events(event: str):
    """
    Restablece el diccionario DOMAIN_EVENTS para un evento específico.
    
    - Si el evento existe, lo vacía (asigna una lista vacía).
    - Si no existe, lo crea automáticamente con una lista vacía.

    Args:
        event (str): Nombre del evento dentro de DOMAIN_EVENTS.
    """
    if event in DOMAIN_EVENTS:
        logger.info(f'# Información del Domain_Event para: {event}')
        logger.info(f'# DOMAIN_EVENT: {DOMAIN_EVENTS[event]}')
    else:
        logger.warning(f'# El evento "{event}" no existe en DOMAIN_EVENTS. Se creará automáticamente.')
    
    DOMAIN_EVENTS[event] = []
    logger.info(f'# DOMAIN_EVENT actualizado para "{event}": {DOMAIN_EVENTS[event]}')

