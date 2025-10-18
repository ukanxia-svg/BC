from abc import ABC, abstractmethod

class ContractRepositoryPort(ABC):
    
    @abstractmethod
    def get_releasable_subtotal_contract_by_id(self, invoice_ids, contract_id):
        """
        Calcula la suma de subtotal_amount para un invoice_id y contract_id específico.

        Args:
        invoice_ids: Arreglo de ids de facturas a relacionar.
        contract_id: El ID del contrato.

        Returns:
        La suma de subtotal_amount o 0 si no se encuentran registros u ocurre un error.
        """
        
    @abstractmethod
    def get_contract_invoiced_amount(self, contract_id):
        """
        Calcula la suma de subtotal_amount para un contrato específico.

        Args:
        contract_id: El ID del contrato.

        Returns:
        La suma de subtotal_amount o 0 si no se encuentran registros u ocurre un error.
        """