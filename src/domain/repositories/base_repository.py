from sqlalchemy import func, or_
from sqlalchemy.sql.expression import cast
from sqlalchemy.dialects.postgresql import TSVECTOR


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

    def advanced_search(self, search_query, search_columns, rank_order=True):
        query = self.session.query(self.model)

        search_vectors = []
        for column_name in search_columns:
            column = getattr(self.model, column_name, None)
            if column is not None:
                search_vector = func.to_tsvector("english", cast(column, TSVECTOR))
                search_vectors.append(search_vector)

        combined_search_vector = func.concat(*search_vectors)

        search_query_ts = func.plainto_tsquery("english", search_query)
        query = query.filter(combined_search_vector.op("@@")(search_query_ts))

        if rank_order:
            rank = func.ts_rank(combined_search_vector, search_query_ts)
            query = query.order_by(rank.desc())

        return query.all()
