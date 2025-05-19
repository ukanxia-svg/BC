from sqlmodel import Session, select
from domain.entities.companies.subsidiary import Subsidiaries


class SubsidiaryRepository():
    def __init__(self, session: Session):
        # super().__init__(model, session)
        self.session_manager = session

    def get_subsidiary_zip_code(self, subsidiary_id):
        statement = select(Subsidiaries.zip_code).where(Subsidiaries.subsidiary_id == subsidiary_id)
        return self.session_manager.exec(statement).one_or_none()