from sqlalchemy import func, or_, select
from sqlalchemy.sql.expression import cast
from sqlalchemy.dialects.postgresql import TSVECTOR
from sqlalchemy import String, Text
from sqlalchemy.inspection import inspect


def get_text_columns(model):
    return [
        attr.key
        for attr in inspect(model).mapper.column_attrs
        if isinstance(attr.columns[0].type, (String, Text))
    ]


class BaseRepository:
    def __init__(self, model, session):
        self.session = session
        self.model = model

    def add(self, entity):
        self.session.add(entity)

    def get_by_id(self, entity_id, primary_key="id"):
        entity = (
            self.session.query(self.model)
            .filter(getattr(self.model, primary_key) == entity_id)
            .first()
        )
        if entity:
            self.session.refresh(entity)
        return entity

    def update(self, entity):
        self.session.merge(entity)

    def delete(self, entity):
        self.session.delete(entity)

    def list_all(self):
        return self.session.query(self.model).all()

    def find_by(self, **kwargs):
        query = self.session.query(self.model)
        for attr, value in kwargs.items():
            attribute = getattr(self.model, attr, None)
            if attribute is not None:
                query = query.filter(attribute == value)
            else:
                raise ValueError(
                    f"Atributo '{attr}' no encontrado en el modelo '{self.model.__name__}'."
                )
        return query.all()

    def find_by_name(self, name):
        return self.session.query(self.model).filter(self.model.name == name).all()

    def exists(self, **kwargs):
        return self.session.query(
            self.session.query(self.model).filter_by(**kwargs).exists()
        ).scalar()

    def create_base_query(self, join_info):
        query = select([self.model])
        for join_model, on_clause in join_info:
            query = query.join(join_model, on_clause)
        return query

    def search(self, search_query, search_columns=None):
        query = self.session.query(self.model)
        conditions = []

        if search_columns is None:
            search_columns = get_text_columns(self.model)

        for column_name in search_columns:
            column = getattr(self.model, column_name, None)
            if column:
                conditions.append(column.ilike(f"%{search_query}%"))

        if conditions:
            query = query.filter(or_(*conditions))

        return query.all()
