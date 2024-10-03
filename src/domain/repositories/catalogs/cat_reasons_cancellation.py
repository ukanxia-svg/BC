from domain.entities.catalogs.cat_reasons_cancellation import CatReasonsCancellation, ReasonsCancellationSubsidiary
from sqlmodel import select

from domain.repositories.base_repository import BaseRepository
from domain.entities.filter import FilterBilling

class CatReasonsCancellationRepository(BaseRepository):
    def __init__(self, session_manager):
        self.session_manager = session_manager

    def get_cancellation_reasons(self, filter):
        query = select(
            CatReasonsCancellation.cat_reasons_cancellation_id,
            CatReasonsCancellation.long_name
        ).join(
            ReasonsCancellationSubsidiary,
            CatReasonsCancellation.cat_reasons_cancellation_id == ReasonsCancellationSubsidiary.cat_reasons_cancellation_id,
        ).where(
            ReasonsCancellationSubsidiary.subsidiary_id == filter.subsidiary_id
        ).where(
            ReasonsCancellationSubsidiary.cat_document_type_id == filter.cat_document_type_id
        )

        return self.session_manager.session.exec(query).all()