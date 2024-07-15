from sqlmodel import select
from domain.entities.invoice.general_public import GeneralPublic
from domain.utils.constants import TZ


class GeneralPublicRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def general_public_add(self, data: GeneralPublic):

        self.session_manager.session.add(data)

    def general_public_delete(self, general_public_id):
        query = select(GeneralPublic).where(
            GeneralPublic.general_public_id == general_public_id
        )
        general_public = self.session_manager.session.exec(query).one()

        self.session_manager.session.delete(general_public)
        self.session_manager.session.commit()
