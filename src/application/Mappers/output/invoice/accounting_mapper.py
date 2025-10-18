from domain.aggregates.invoice_aggregate import InvoiceAggregate

def accounting_mapper(data: dict, agg: InvoiceAggregate) -> dict:
    for output in data.get("invoice", []):
        inv = agg.invoice
        del output["email"]
        del output["created_by"]
        output.update({
            "object_status_id":     str(inv.object_status_id),
            "date_create":          inv.date_create,
            "date_invoice":         inv.date_invoice,
            "date_upgrade":         inv.date_upgrade,
            "iva_amount":           inv.iva_amount,
            "ieps_amount":          inv.ieps_amount,
            "iva_amount_withheld":  inv.iva_amount_withheld,
            "amount_retained":      inv.amount_retained,
            "payment_condition":    inv.payment_condition,
            "is_electronic":        str(inv.is_electronic),
            "days_antiquity":       inv.days_antiquity,
            "cat_invoice_outer_id_id": None,
            "date_maturity":        str(inv.date_maturity or ""),
            "date_block_customer":  str(inv.date_block_customer or ""),
            "discount":             inv.discount,
            "cost_center":          inv.cost_center or "",
        })

        lines = []
        for detail in agg.details:
            lines.append({
                "quantity":               detail.quantity,
                "unit_price":             detail.unit_price,
                "discount":               detail.discount,
                "subtotal":               detail.subtotal,
                "iva_amount":             detail.iva_amount,
                "iva_amount_withheld":    detail.iva_amount_withheld,
                "ieps_amount":            detail.ieps_amount,
                "total":                  detail.total,
                "ieps_cat_taxes_id":      detail.ieps_cat_taxes_id,
                "withheld_iva_cat_taxes_id": detail.withheld_iva_cat_taxes_id,
                "numero_identificacion":  detail.numero_identificacion,
                "cost_center":            detail.cost_center or "",
            })
        output["invoice_details"] = lines

        output.setdefault("invoice_fixed_data", {})
        output["invoice_fixed_data"]["indoor_number"] = agg.fixed_data.indoor_number

    return data
