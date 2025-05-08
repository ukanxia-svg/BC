from sqlmodel import select
from domain.entities.catalogs.cat_bank_link import CatBankLink
from domain.entities.catalogs.cat_concept_payment import ConceptPayment
from domain.repositories.base_repository import BaseRepository
from domain.utils.constants import Subsidiaries


class ConceptPaymentRepository(BaseRepository):
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def get_concept_payment(self, filters):
        if str(filters.subsidiary_id) == Subsidiaries.NACIONAL.value:
            query = select(ConceptPayment).where(
                ConceptPayment.subsidiary_id == filters.subsidiary_id
            )
        else:
            query = select(ConceptPayment).where(ConceptPayment.subsidiary_id.is_(None))

        results = self.session_manager.session.exec(query).all()

        data = [
            {
                "cat_concept_payment_id": item.cat_concept_payment_id,
                "description": item.description,
                "concept_key": item.concept_key,
            }
            for item in results
        ]

        return data
    
    def get_id_by_short_name(self, short_name: str):
        session = self.session_manager.session
        SUBSIDIARY_NACIONAL = Subsidiaries.NACIONAL.value

        return session.execute(
            select(ConceptPayment.cat_concept_payment_id)
            .where(ConceptPayment.short_name == short_name.strip().upper())
            .where(ConceptPayment.subsidiary_id == SUBSIDIARY_NACIONAL)
            .limit(1)
        ).scalar_one_or_none()

class BankLinkRepository(BaseRepository):
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def get_bank_link(self):
        query = select(CatBankLink)

        results = self.session.exec(query).all()

        data = [
            {
                "cat_bank_link_id": item.cat_bank_link_id,
                "name": item.name,
            }
            for item in results
        ]

        return data