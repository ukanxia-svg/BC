from domain.utils.business_constants import Business_constants
from domain.utils.constants import Subsidiaries, CatCompanies
from infrastructure.repositories.Subsidiaries.subsidiary_repository import SubsidiaryRepository


class XMLValidator:
    
    def __init__(self, repositories: dict):
        self.repositories = repositories
		
    
    @staticmethod
    def validate_zip_code(zip_code: str) -> bool:
        """
        Valida el formato del código postal.

        Args:
            zip_code (str): Código postal a validar.

        Returns:
            bool: True si el código postal es válido (5 dígitos), False en caso contrario.
        """
        return len(zip_code) == 5 and zip_code.isdigit()


    def get_zip_code(self, rfc: str, company_id: str, subsidiary_id: str, zip_code: str, cp: str ) -> str:
        """
        Devuelve el código postal de acuerdo a las reglas de negocio:

        1. Si el RFC no es el público general, retorna `cp`.
        2. Si la compañía es TVA:
           a. Si la subsidiaria es NACIONAL, retorna `zip_code`.
           b. En cualquier otra subsidiaria, consulta el zip code en el repositorio.
        3. En otros casos, retorna `zip_code`.

        Args:
            subsidiaries: Fuente de datos para consultar subsidiarias.
            rfc (str): RFC del cliente.
            company_id (str): Identificador de la compañía.
            subsidiary_id (str): Identificador de la subsidiaria.
            zip_code (str): Código postal principal.
            cp (str): Código postal alternativo.

        Returns:
            str: Código postal resultante.
        """
        # Regla 1: Si el RFC no es el público general, retorna cp
        if rfc != Business_constants.RFC_GENERAL_PUBLIC:
            return cp

        # Reglas específicas para TVA
        if company_id == CatCompanies.TVA.value:
            if subsidiary_id == Subsidiaries.NACIONAL.value:
                return zip_code
            # TODO: No usar repositorio en el dominio, pero por ahora se mantiene para compatibilidad
            return self.repositories.get("Subsidiary").get_subsidiary_zip_code(subsidiary_id)

        return zip_code
