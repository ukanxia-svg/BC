from math import ceil
from typing import Dict, List


def paginate(query_builder, session, model, cursor_id=None, limit=10):
    primary_key_name = getattr(model, "__primary_key_name__", "id")

    count_query = query_builder.build_count()
    total_records = session.execute(count_query).scalar()

    total_pages = ceil(total_records / limit) if limit else 1
    current_page = (cursor_id // limit) + 1 if cursor_id else 1

    if cursor_id is not None:
        query_builder.add_condition(getattr(model, primary_key_name) > cursor_id)

    query_builder.add_order_by(getattr(model, primary_key_name))
    query_builder.set_limit(limit)

    query = query_builder.build()
    results = session.execute(query).mappings().all()

    if results:
        next_cursor = getattr(results[-1], primary_key_name)
        current_cursor = (
            cursor_id
            if cursor_id is not None
            else getattr(results[0], primary_key_name)
        )
    else:
        next_cursor = None
        current_cursor = cursor_id

    is_first_page = cursor_id is None or cursor_id == 0
    is_last_page = len(results) < limit or not next_cursor
    has_previous = not is_first_page
    has_next = not is_last_page

    return {
        "records": results,
        "total_records": total_records,
        "total_pages": total_pages,
        "current_page": current_page,
        "limit": limit,
        "current_cursor": current_cursor,
        "next_cursor": next_cursor,
        "is_first_page": is_first_page,
        "is_last_page": is_last_page,
        "has_previous": has_previous,
        "has_next": has_next,
        "records_in_page": len(results),
    }
    
    
def paginateCatalogs(data: List[Dict], page: int, page_size: int):
    if len(data) == 1 and isinstance(data[0], list):
        data = data[0]
    total_items = len(data)
    start_index = max((page - 1) * page_size, 0)
    end_index = min(start_index + page_size, len(data))
    paginated_data = data[start_index:end_index]
    return {
        "page": page,
        "page_size": page_size,
        "total_items": total_items,
        "data": paginated_data,
    }
