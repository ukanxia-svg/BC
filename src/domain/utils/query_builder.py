from datetime import datetime
from sqlalchemy import func, select, desc
from domain.utils.data_sanitization_utils import formattedStartEndDate


class QueryBuilder:
    def __init__(self, base_model):
        self.base_model = base_model
        self.query = select(*[column for column in base_model.__table__.c])
        self.selected_columns = []
        self.has_joined = False
        self.conditions = []
        self.order_by = None
        self.limit = None

    def reset_query(self):
        self.query = select(*[column for column in self.base_model.__table__.c])
        self.selected_columns = []
        self.has_joined = False
        self.conditions = []
        self.order_by = None
        self.limit = None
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

    def add_date_range_condition(self, column, start_date, end_date):
        if start_date and end_date:
            init, end = formattedStartEndDate(start_date, end_date)
            condition = column.between(init, end)
        elif start_date:
            init, _ = formattedStartEndDate(start_date, None)
            condition = column >= init
        elif end_date:
            _, end = formattedStartEndDate(None, end_date)
            condition = column <= end

        self.add_condition(condition)
        return self

    def add_condition_if_present(self, column, value):
        if value is not None:
            self.add_condition(column == value)
        return self

    def add_order_by(self, column, ascending=True):
        if ascending:
            self.order_by = column
        else:
            self.order_by = desc(column)
        return self

    def set_limit(self, limit):
        self.limit = limit
        return self

    def build_count(self):
        count_query = select(func.count()).select_from(self.base_model.__table__)
        for condition in self.conditions:
            count_query = count_query.where(condition)
        return count_query

    def build(self):
        for condition in self.conditions:
            self.query = self.query.where(condition)
        if self.selected_columns:
            self.query = self.query.with_only_columns(*self.selected_columns)
        if self.order_by:
            self.query = self.query.order_by(self.order_by)
        if self.limit is not None:
            self.query = self.query.limit(self.limit)
        return self.query


def apply_strategies(query_builder, strategies, table):
    for strategy in strategies:
        strategy.apply(query_builder, table)


def apply_filters(query_builder, filter, table):
    for attribute, value in vars(filter).items():
        if hasattr(table, attribute) and value is not None:
            query_builder.add_condition(getattr(table, attribute) == value)


def configure_query(filter, strategies, table):
    query_builder = QueryBuilder(table)
    apply_strategies(query_builder, strategies, table)
    # self.add_common_joins(query_builder)
    if filter:
        apply_filters(query_builder, filter, table)
    return query_builder
