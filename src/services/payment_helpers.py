from __future__ import annotations

from datetime import datetime, date
from decimal import Decimal, InvalidOperation
from typing import Optional

def _normalize_ref(s: str | None) -> str:
    return "".join((s or "").strip().split()).upper()

def _normalize_account(s: str | None) -> str:
    return (s or "").strip().lstrip("0")

def _coerce_to_date(value: date | datetime | str | None) -> Optional[date]:
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, str):
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
            try:
                return datetime.strptime(value, fmt).date()
            except ValueError:
                continue
    return None

def _to_decimal_or_none(value) -> Optional[Decimal]:
    if value in (None, "", " "):
        return None
    try:
        return Decimal(value)
    except (InvalidOperation, TypeError, ValueError):
        return None

def _apply_updates(obj, formapago_id: Optional[str], concept_payment_id: Optional[str], updated_by: str, now: datetime, session) -> None:
    if formapago_id:
        obj.cat_formapago_sat_id = formapago_id
    if concept_payment_id:
        obj.cat_concept_payment_id = concept_payment_id
    obj.updated_by = updated_by
    obj.updated_at = now
    session.add(obj)
