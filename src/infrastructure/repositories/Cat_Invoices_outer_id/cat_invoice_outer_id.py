from domain.entities.catalogs.cat_invoices_outer_id import CatInvoicesOuterId
from sqlmodel import Session, select

class CatInvoicesOuterIdRepository:
    def __init__(self, session: Session) -> None:
        self.session = session
    
    def insert(self, data):
        self.session.add(data)

    def get_invoice_outer_value(self, company_id, customer_id, cie_sap):
        statement = select(CatInvoicesOuterId.invoice_outer_id_value).where(
            (CatInvoicesOuterId.company_id == company_id) & 
            (CatInvoicesOuterId.customer_id == customer_id)
        ) 
        result = self.session.exec(statement).one_or_none()        
        return result if result else (cie_sap if cie_sap else "")
