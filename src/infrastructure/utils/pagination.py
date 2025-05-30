import math

def create_pagination_dict(page, max_rows, count, results) -> dict:
    pages = math.ceil(count / max_rows)
    has_more = page <  pages
    return {
        "total": count,
        "items": results,
        "page": page,
        "pages": pages,
        "next_page": page + 1 if has_more else None,
        "prev_page": page - 1 if page > 1 else None,
        "has_more": has_more,
    }