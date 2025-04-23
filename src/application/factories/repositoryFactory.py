from infrastructure.session_manager import SessionManager
from domain.repositories.invoice.invoice_repository import (
    InvoiceRepository, InvoiceFixDataRepository)
from domain.repositories.addendas.addendas import RegisterAddendasRepository

def create_repository_bundle():
    session_manager = SessionManager()

    return {
        "session": session_manager,
        "invoice": InvoiceRepository(session_manager),
        "invoice_fixed_data": InvoiceFixDataRepository(session_manager),
        "addendas": RegisterAddendasRepository(session_manager),
    }
