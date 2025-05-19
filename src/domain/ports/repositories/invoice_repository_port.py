from abc import ABC, abstractmethod

class InvoiceRepositoryPort(ABC):
    
    @abstractmethod
    def insert(self, invoice_ids, contract_id):
        """Insert a new invoice into the repository."""
        pass
