DOMAIN_EVENTS = {
    "billing-collect.invoice.create.in": [
        {"event": "billing-collect.invoice.created.out", "data": ""},
        "billing-collect.invoice.created",
    ],
    "billing-collect.credit-note.create.in": [
        {"topic": "billing-collect.credit-note.create.out", "data": ""}
    ],
    "billing-collect.payment.create.in": ["billing-collect.payment.created.out"],
}
