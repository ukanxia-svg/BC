def convert_context_filters_to_dict(filter):
    return [
        {"field": f.field, "operator": f.operator, "value": f.value}
        for f in filter
    ]
    
def convert_context_pagination_to_dict(pagination):
    if pagination:
        return {
            "page": pagination.page,
            "max_rows": pagination.max_rows,
            "field_order": pagination.field_order,
            "order": pagination.order,
        }

    return {}