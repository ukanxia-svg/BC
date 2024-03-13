from domain.entities.credit.credit import CreditNote

class CreditNoteRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def credit_note_add(self, creditNote: CreditNote):
        self.session_manager.session.add(creditNote)