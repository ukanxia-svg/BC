from sqlmodel import Session, select
from typing import Optional
from domain.entities.subsidiaries.subsidiary import SubsidiaryParameters


class SubsidiaryParametersRepository:
    """
    Repositorio para manejar los parámetros de configuración de sucursales
    """
    
    def __init__(self, session: Session):
        self.session = session
    
    def get_by_subsidiary_id(self, subsidiary_id: str) -> Optional[SubsidiaryParameters]:
        """
        Obtiene los parámetros de configuración de una sucursal específica.
        
        Args:
            subsidiary_id: ID de la sucursal
            
        Returns:
            SubsidiaryParameters o None si no existe
        """
        statement = select(SubsidiaryParameters).where(
            SubsidiaryParameters.subsidiary_id == subsidiary_id
        )
        return self.session.exec(statement).first()
    
    def get_all(self) -> list[SubsidiaryParameters]:
        """
        Obtiene todos los parámetros de sucursales.
        
        Returns:
            Lista de SubsidiaryParameters
        """
        statement = select(SubsidiaryParameters)
        return self.session.exec(statement).all()

