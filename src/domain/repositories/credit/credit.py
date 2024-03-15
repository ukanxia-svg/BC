from domain.entities.credit.credit import CreditNote, CreditNoteDetail, CreditNoteFixedData, CreditNoteInvoice

class CreditNoteRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def credit_note_add(self, creditNote: CreditNote):
        self.session_manager.session.add(creditNote)

    def credit_note_search(self, filter):
        self.session_manager.session.get(filter)

class CreditNoteDetailRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def credit_note_detail_add(self, creditNoteDetail: CreditNoteDetail):
        self.session_manager.session.add(creditNoteDetail)

class CreditNoteFixedDataRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def credit_note_fixed_data_add(self, creditNoteFixedData: CreditNoteFixedData):
        self.session_manager.session.add(creditNoteFixedData)

class CreditNoteInvoiceRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager
    
    def add_credit_note_invoince(self, creditNoteInvoice: CreditNoteInvoice):
        self.session_manager.session.add(creditNoteInvoice)