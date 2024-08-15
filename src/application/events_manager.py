DOMAIN_EVENTS = {
    "billing-collect.invoice.create.in": [
        {"event": "billing-collect.invoice.created.out", "data": ""},
        "billing-collect.invoice.created",
    ],
    "billing-collect.credit-note.create.in": [
        {"event": "billing-collect.credit-note.create.out", "data": ""},
        "billing-collect.credit-note.created",
    ],
    "billing-collect.payment.create.in": ["billing-collect.payment.created.out"],
}
