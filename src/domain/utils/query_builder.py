from sqlalchemy import select


class QueryBuilder:
    def __init__(self, base_model):
        self.base_model = base_model
        self.query = select(*[column for column in base_model.__table__.c])
        self.selected_columns = []
        self.has_joined = False
        self.conditions = []

    def reset_query(self):
        self.query = select(*[column for column in self.base_model.__table__.c])
        self.selected_columns = []
        self.has_joined = False
        self.conditions = []
        return self

    def add_select_columns(self, *columns):
        self.selected_columns.extend(columns)
        return self

    def add_join(self, join_model, condition, is_outer=False):
        self.has_joined = True
        if is_outer:
            self.query = self.query.outerjoin(join_model, condition)
        else:
            self.query = self.query.join(join_model, condition)
        return self

    def add_condition(self, condition):
        self.conditions.append(condition)
        return self

    def build(self):
        for condition in self.conditions:
            self.query = self.query.where(condition)
        if self.selected_columns:
            self.query = self.query.with_only_columns(*self.selected_columns)
        return self.query
