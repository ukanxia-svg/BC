class PaymentSupplementError(Exception):
    def __init__(self, error):
        super().__init__(str(error))
        self.error = error

def apply_filter(query, value, column, filter_type="in", second_value=None):
    if value is None:
        return query
    if filter_type == "in":
        return query.where(column.in_(value))
    elif filter_type == "between" and second_value is not None:
        return query.where(column.between(value, second_value))
    elif filter_type == "greater":
        return query.where(column > value)
    elif filter_type == "lesser":
        return query.where(column < value)
    elif filter_type == "equal":
        return query.where(column == value)
    return query

def ensure_instance_or_exception(instance, error_message):
    if instance is None:
        raise PaymentSupplementError(error_message)