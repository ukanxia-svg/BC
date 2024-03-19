from domain.entities.credit.credit import CreditNote, CreditNoteDetail, CreditNoteFixedData, CreditNoteInvoice
from domain.entities.filter import FilterCreditNotes
from sqlmodel import select
class CreditNoteRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def credit_note_add(self, creditNote: CreditNote):
        self.session_manager.session.add(creditNote)

    def credit_note_search(self, filter: FilterCreditNotes):
        query = select(CreditNote)

        if filter.credit_note_folio != None:
            query = query.where(CreditNote.number == filter.credit_note_folio)
        if filter.date != None:
            query = query.where(CreditNote.credit_note_date == filter.date)
        if filter.client != None:
            query = query.join()
        if filter.id_client != None:
            print("Join")
        if filter.status != None:
            print("Join")
        if filter.subtotal != None:
            query = query.where(CreditNote.subtotal == filter.subtotal)
        if filter.tax != None:
            query = query.where(CreditNote.tax_amount == filter.tax)
        if filter.total != None:
            query = query.where(CreditNote.total == filter.total)
        if filter.currency != None:
            print("Join")  
        

        print("Filtered info: ", self.session_manager.session.exec(query).all())
        return self.session_manager.session.exec(query).all()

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