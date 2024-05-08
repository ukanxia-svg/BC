import ast
import re
import uuid
import datetime
from decimal import Decimal
from typing import Any


def preprocess_string(s):
    s = s.translate({ord("\u0001"): None})
    s = re.sub(r"UUID\('([0-9a-fA-F\-]+)'\)", r"uuid.UUID('\1')", s)
    s = re.sub(r"Decimal\('([^']+)'\)", r"Decimal('\1')", s)
    return s


def safe_eval(data_str):
    data_str = preprocess_string(data_str)
    try:
        # Usar eval de manera segura
        return eval(
            data_str,
            {
                "__builtins__": None,
                "uuid": uuid,
                "Decimal": Decimal,
                "datetime": datetime,
            },
            {},
        )
    except Exception as e:
        print(f"Error al evaluar: {e}")
        return None


def deep_jsonable_encoder(obj: Any) -> Any:
    if isinstance(obj, str):
        obj = safe_eval(obj)

    if obj is None:
        return None
    elif isinstance(obj, (str, int, float)):
        return obj
    elif isinstance(obj, list):
        return [deep_jsonable_encoder(item) for item in obj]
    elif isinstance(obj, dict):
        return {key: deep_jsonable_encoder(value) for key, value in obj.items()}
    elif isinstance(obj, (datetime.datetime, datetime.date)):
        return obj.isoformat()
    elif isinstance(obj, Decimal):
        return float(obj)
    elif isinstance(obj, uuid.UUID):
        return str(obj)
    elif isinstance(obj, set):
        return [deep_jsonable_encoder(item) for item in obj]
    elif isinstance(obj, tuple):
        return tuple(deep_jsonable_encoder(item) for item in obj)
    else:
        return obj


data = {
    "data": {
        "records": [
            "{'payment_id': UUID('018f406c-834c-71a0-820a-71dec7448bb3'), 'customer_id': UUID('018e9f60-fe43-781d-ab0a-9b576876d143'), 'customer_name': 'MISAEL J TOVAR', 'subsidiary_id': UUID('a6c95600-4146-431d-afe8-5fa5a6048725'), 'subsidiary_name': 'QUERETARO', 'company_id': None, 'company_name': None, 'payment_date': '2024-01-01 00:00:00+00', 'total_amount': 100.0, 'subtotal_amount': 84.0, 'cat_tax_id': UUID('018e773b-c53f-7864-abff-e960c9bc9f22'), 'cat_tax_name': 'IVA 16', 'tax_amount': Decimal('16.0'), 'financial_expense': Decimal('12'), 'serial_number': '9a6f49e6-8792-41bc-882d-b6a32d3f06e6', 'description': 'Pago de sap prueba 2', 'bank_account': '0000000456', 'bank_link': '10101010155', 'cat_formapago_sat_id': UUID('018e772e-5020-7bc5-9613-da8ea93739ed'), 'cat_formapago_sat_name': 'TRANSFERENCIA', 'cat_banking_institution_id': UUID('018e7714-f5ee-7095-b777-dce8a26f9664'), 'cat_banking_institution_name': 'BBVA Bancomer', 'cat_moneda_sat_id': UUID('9905f682-66ca-421d-bbcf-415233120f52'), 'cat_moneda_sat_name': 'PESOS', 'customers_reference_key': None, 'reference_bankfeed': 'demo', 'object_status_id': UUID('018ef37c-426d-7221-a76b-45d3cdfcc882'), 'object_status_name': 'SIN APLICAR'}"
        ],
        "total_records": 9,
        "total_pages": 9,
        "current_page": 1,
        "limit": 1,
        "current_cursor": "",
        "next_cursor": "018f406c-834c-71a0-820a-71dec7448bb3",
        "is_first_page": "true",
        "is_last_page": "false",
        "has_previous": "false",
        "has_next": "true",
        "records_in_page": 1,
    }
}

encoded_data = deep_jsonable_encoder(data)
print(encoded_data)
