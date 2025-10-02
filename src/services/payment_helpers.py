from __future__ import annotations
from decimal import ROUND_HALF_UP, Decimal

from services.bank_deposit import filter_bank_deposit_fields


def _nz(s: str | None) -> str:
            """String seguro sin espacios, en mayúsculas (para refs)."""
            return "".join((s or "").strip().split()).upper()

def _s(s) -> str:
    """String seguro sin tocar espacios (para campos libres)."""
    return "" if s is None else str(s)

def _to_float(val) -> float:
    if val is None:
        return 0.0
    try:
        return float(str(val).replace(",", "").strip())
    except (ValueError, TypeError):
        return 0.0

from decimal import Decimal, ROUND_HALF_UP, InvalidOperation, localcontext

def _calc_tax(amount: float | str, tax_percent: float | str) -> tuple[float, float]:
    if isinstance(amount, str):
        amt_str = amount.replace(',', '').strip()
        if not amt_str:
            raise ValueError("Amount cannot be empty after cleaning")
    else:
        amt_str = str(amount)

    if isinstance(tax_percent, str):
        tp_str = tax_percent.strip().rstrip('%').replace(',', '').strip()
        if not tp_str:
            raise ValueError("Tax percent cannot be empty after cleaning")
    else:
        tp_str = str(tax_percent)

    try:
        amt = Decimal(amt_str)
        rate = Decimal(tp_str) / Decimal('100')
    except (InvalidOperation, ValueError, TypeError) as e:
        raise ValueError(
            f"Invalid numeric values: amount='{amount}', tax_percent='{tax_percent}'"
        ) from e

    with localcontext() as ctx:
        ctx.rounding = ROUND_HALF_UP

        if rate <= Decimal('0'):
            subtotal = amt
            tax_amount = Decimal('0')
        else:
            subtotal = (amt / (Decimal('1') + rate)).quantize(Decimal('0.01'))
            tax_amount = (amt - subtotal).quantize(Decimal('0.01'))

    return float(tax_amount), float(subtotal)

def _validate_and_enrich_item(
    raw: dict,
    *,
    customers_repo,
    formapago_repo,
    concept_repo,
    tax_repo,
    created_by: str,
) -> tuple[dict | None, str | None]:
    """
    Valida y devuelve un dict enriquecido listo para insert/update.
    En error devuelve (None, 'mensaje').
    """
    customer_short = _s(raw.get("customer_short_name")).strip()
    customer_id = customers_repo.exist_customer_by_short_name(customer_short)
    if not customer_id:
        return None, f"Cliente con short_name '{customer_short}' no se encuentra en la base de datos."

    fp_short = _s(raw.get("cat_formapago_sat")).strip()
    if not fp_short:
        return None, "El campo 'cat_formapago_sat' es obligatorio."
    cp_short = _s(raw.get("cat_concept_payment")).strip()
    if not cp_short:
        return None, "El campo 'cat_concept_payment' es obligatorio."

    cat_formapago_id = formapago_repo.get_id_by_short_name(fp_short)
    if not cat_formapago_id:
        return None, f"Forma de pago '{fp_short}' no encontrada."

    cat_concept_payment_id = concept_repo.get_id_by_short_name(cp_short)
    if not cat_concept_payment_id:
        return None, f"Concepto de pago '{cp_short}' no encontrado."

    tax_percent = _to_float(_s(raw.get("tax_percentage")).strip())
    amount = _to_float(raw.get("payment_amount"))
    tax_amount, subtotal = _calc_tax(amount, tax_percent)
    cat_tax_id = tax_repo.get_cat_tax_id_by_tax_percentage(tax_percent)

    enriched = dict(raw)
    enriched.update(
        {
            "cat_formapago_sat_id": cat_formapago_id,
            "cat_concept_payment_id": cat_concept_payment_id,
            "updated_by": created_by,
            "created_by": created_by,
            "customer_id": str(customer_id),
            "tax_amount": tax_amount,
            "subtotal_amount": subtotal,
            "cat_tax_id": str(cat_tax_id) if cat_tax_id else None,
        }
    )
    return enriched, None

def _match_payments_sap(repo_ident, items: list[dict]) -> tuple[dict, set[str]]:
    """Devuelve (mapa ref_normalizada->payment_id_en_SAP, set de refs)"""
    matched = repo_ident.exist_identified_payment_in_payment_sap(items)
    ref_to_id = { _nz(p.get("reference")): p.get("payment_id") for p in matched }
    return ref_to_id, set(ref_to_id.keys())

def _not_related(items: list[dict], already_related_ids: set[str]) -> list[dict]:
    """Filtra los que no tienen payment_id o no están ya relacionados."""
    result = []
    for p in items:
        pid = p.get("payment_id")
        if not pid or pid not in already_related_ids:
            result.append(p)
    return result

def _build_partial_payment_data(payment, bank_deposit_obj, effective_customer_id: str | None) -> dict:
    payment_dict = {
        "payment_id": str(payment.payment_id),
        "total_amount": _s(payment.total_amount),
        "subtotal_amount": _s(payment.subtotal_amount),
        "tax_amount": _s(payment.tax_amount),
        "financial_expense": _s(payment.financial_expense),
        "cat_moneda_sat_id": _s(payment.cat_moneda_sat_id),
        "bank_account": _s(payment.bank_account),
        "bank_link": _s(payment.bank_link),
        "cat_banking_institution_id": _s(payment.cat_banking_institution_id),
        "reference_bankfeed": _s(payment.reference_bankfeed),
        "serial_number": _s(payment.serial_number),
        "payment_date": _s(payment.payment_date),
        "description": _s(payment.description),
        "bank_deposit_id": _s(payment.bank_deposit_id),
        "cat_tax_id": _s(payment.cat_tax_id),
        "customer_id": _s(effective_customer_id),
        "cat_formapago_sat_id": _s(payment.cat_formapago_sat_id),
        "cat_concept_payment_id": _s(payment.cat_concept_payment_id),
    }
    return {
        "payment": [payment_dict],
        "bank_deposit": (
            filter_bank_deposit_fields(bank_deposit_obj.model_dump(mode="json"))
            if bank_deposit_obj
            else None
        ),
    }