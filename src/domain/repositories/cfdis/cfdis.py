import pendulum
from sqlmodel import select
from domain.utils.constants import TZ
from domain.entities.credit.credit import CfdisRelationship


class CFDIRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def cfdi_add_relationship(self, data: CfdisRelationship):
        data.date = pendulum.now(tz=TZ)

        self.session_manager.session.add(data)

    def cfdi_delete_relationship(self, cfdi_relationship_id):
        query = select(CfdisRelationship).where(
            CfdisRelationship.cfdi_relationship_id == cfdi_relationship_id
        )
        cfdi_relationship = self.session_manager.session.exec(query).one()

        self.session_manager.session.delete(cfdi_relationship)
        self.session_manager.session.commit()
