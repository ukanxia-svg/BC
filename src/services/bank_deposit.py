def filter_bank_deposit_fields(bank_deposit_dict):
    valid_fields = {
        "bank_deposit_id",
        "bankfeed_payment_id",
        "cat_banking_institution_id",
        "customer_id",
        "subsidiary_id",
        "company_id",
        "concept",
        "bank_account",
        "bank_link",
        "bank_deposit_date",
        "serial_number",
        "cat_formapago_sat_id",
        "total_amount",
        "cat_moneda_sat_id",
        "reference_bankfeed",
        "exchange_type",
        "customers_reference_key",
        "object_status_id",
        "created_by",
        "created_at",
        "updated_by",
        "updated_at",
        "payment_id",
        "operation_number",
        "banco_emisor",
        "rfc_emisor",
        "banco_ordenante",
        "rfc_ordenante",
        "banco_receptor",
        "rfc_receptor",
        "customer_integration_id",
    }
    return {
        k: str(v) if v is not None else ""
        for k, v in bank_deposit_dict.items()
        if k in valid_fields
    }