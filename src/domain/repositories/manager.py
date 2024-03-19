import uuid
from sqlmodel import delete
from domain.entities.filter import FilterBilling


class RepositoryManager:
    def __init__(self, session_manager, entity=None) -> None:
        self.session_manager = session_manager
        self.entity = entity

    def insert(self, data_entity):
        self.session_manager.session.add(data_entity)

    def get_by_id(self, entity_id: uuid):
        return self.session_manager.session.get(self.entity, entity_id)

    def delete_by_id(self, entity_id, column):
        self.session_manager.session.exec(
            delete(self.entity).where(getattr(self.entity, column) == entity_id)
        )

    def delete_Relationship(
        self, foreign_key1, foreign_key2, column_name, column_name2
    ):
        self.session_manager.session.exec(
            delete(self.entity).where(
                getattr(self.entity, column_name) == foreign_key1,
                getattr(self.entity, column_name2) == foreign_key2,
            )
        )

    def list(self, query, filter: FilterBilling):
        query_limit = query.offset(filter.page).limit(filter.max_rows)
        response = self.session_manager.session.exec(query_limit)
        return response.all()
