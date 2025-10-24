from sqlalchemy import text
from contextlib import contextmanager
from infrastructure.session_manager import SessionManager
from domain.utils.constants import SCHEMA_BILLING
import logging

logger = logging.getLogger(__name__)

class SequenceRepository:
    """
    Repositorio que gestiona secuencias en PostgreSQL de forma aislada.
    Cada método abre su propia sesión y la cierra automáticamente.
    """
    @contextmanager
    def _get_session(self):
        with SessionManager() as session_manager:
            yield session_manager.session

    def get_nextval(self, sequence_name: str) -> int:
        """
        Obtiene el siguiente valor de la secuencia (avanza la secuencia).
        Siempre abre y cierra una sesión exclusiva.
        """
        value = None
        with self._get_session() as session:
            result = session.exec(
                text(f'SELECT nextval(\'{SCHEMA_BILLING}."{sequence_name}"\');')
            )
            value = result.scalar()
            logger.info(f"Creacion de sequencia: {sequence_name} resultado: {value}")
        return value

    def get_currval(self, sequence_name: str) -> int:
        """
        Obtiene el último valor usado en la secuencia en esta sesión (no avanza).
        Solo funciona si antes ya se llamó a nextval en la MISMA sesión.
        """
        value = None
        with self._get_session() as session:
            result = session.exec(
                text(f'SELECT currval(\'{SCHEMA_BILLING}."{sequence_name}"\');')
            )
            value = result.scalar()
            logger.info(f"Creacion de sequencia: {sequence_name} resultado: {value}")
        return value