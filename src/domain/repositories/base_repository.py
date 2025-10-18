from sqlalchemy import func, or_, select, and_, distinct
from sqlalchemy.sql import operators
from sqlalchemy.sql.expression import cast
from sqlalchemy.dialects.postgresql import TSVECTOR
from sqlalchemy import String, Text
from sqlalchemy.inspection import inspect

from infrastructure.session_manager import SessionManager


def get_text_columns(model):
    return [
        attr.key
        for attr in inspect(model).mapper.column_attrs
        if isinstance(attr.columns[0].type, (String, Text))
    ]


def criteria_with_operators(model, criteria):
    filters = []
    for field, (operator, value) in criteria.items():
        attribute = getattr(model, field, None)
        if attribute is not None:
            filters.append(operator(attribute, value))
        else:
            raise ValueError(
                f"Atributo '{field}' no encontrado en el modelo '{model.__name__}'."
            )
    return filters


class BaseRepository:
    def __init__(self, model, session):
        self.session = session
        self.model = model
        self.UPDATE_DATA = (lambda new_data, data_to_update: 
            map(lambda key: setattr(data_to_update, key, new_data[key]), new_data))

    def insert(self, obj):
        self.session.add(obj)
        self.session.commit()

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

    def get_data_by_id(self, model, entity_id):
        if isinstance(self.session, SessionManager):
            self.session = self.session.session
            
        return self.session.get(model, entity_id)

    def get_data_by_cfdi_id(self, model, cfdi_id):
        return self.session.query(model).filter(model.cfdi_id == cfdi_id).first()
    
    def get_data_by_regimenfiscal(self, model, regimenfiscal_sat):
        return self.session.query(model).filter(model.regimenfiscal_sat == regimenfiscal_sat).first()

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

    def find_by_with_joins(
            self,
            filters,
            joins=None,
            additional_criteria=None,
            selected_columns=None,
            distinct_results=False,
    ):
        if selected_columns:
            query = self.session.query(*selected_columns)
        else:
            query = self.session.query(self.model)

        query = query.select_from(self.model)

        if joins:
            for join_model, left_column, right_column in joins:
                query = query.join(join_model, left_column == right_column)

        query = query.filter(and_(*filters))

        if additional_criteria:
            for model, criteria in additional_criteria.items():
                additional_filters = criteria_with_operators(model, criteria)
                query = query.filter(and_(*additional_filters))

        if distinct_results:
            query = query.distinct()

        statement = query.statement

        from sqlalchemy.dialects import postgresql

        compiled_stmt = statement.compile(
            dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True}
        )
        print(str(compiled_stmt))

        result = query.all()

        return result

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

    def find_data_by_name(self, model, name):
        return self.session.query(model).filter(model.name == name).first()
    
    def find_by_short_name(self, model, shortName):
        return self.session.query(model).filter(model.short_name == shortName).first()

    def delete_by(self, **kwargs):
        query = self.session.query(self.model)
        for attr, value in kwargs.items():
            attribute = getattr(self.model, attr, None)
            if attribute is not None:
                query = query.filter(attribute == value)
            else:
                raise ValueError(
                    f"Atributo '{attr}' no encontrado en el modelo '{self.model.__name__}'."
                )
            
        query.delete(synchronize_session=False)
        self.session.commit()

    def find_by_year(self, date_field: str, year: int, **equals):
        query = self.session.query(self.model)

        date_attr = getattr(self.model, date_field, None)
        if date_attr is None:
            raise ValueError(
                f"Atributo '{date_field}' no encontrado en el modelo '{self.model.__name__}'."
            )

        query = query.filter(func.extract("year", date_attr) == year)

        for attr, value in equals.items():
            column = getattr(self.model, attr, None)
            if column is None:
                raise ValueError(
                    f"Atributo '{attr}' no encontrado en el modelo '{self.model.__name__}'."
                )
            query = query.filter(column == value)

        return query.all()