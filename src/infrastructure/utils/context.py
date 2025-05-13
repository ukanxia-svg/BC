def convert_proto_filters_to_dict(proto_filters):
    return [
        {"field": f.field, "operator": f.operator, "value": f.value}
        for f in proto_filters
    ]
    
def convert_proto_pagination_to_dict(proto_pagination):
    if proto_pagination:
        return {
            "max_rows":    proto_pagination.max_rows,
            "field_order": proto_pagination.field_order,
            "order":       proto_pagination.order,
        }

    return {}