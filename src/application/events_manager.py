DOMAIN_EVENTS = {
    "billing-collect.invoice.create.in": [
        {"event": "billing-collect.invoice.created.out", "data": ""},"billing-collect.invoice.created"
    ],
    "negotiation.customers.created":[
        {"event": "billing-collect.invoice-request.update.in", "data": ""},
    ],
    "billing-collect.credit-note.create.in": [
        {"event": "billing-collect.credit-note.created.out", "data": ""},"billing-collect.credit-note.created"
    ],
    "billing-collect.payment.create.in": [
        {"event": "billing-collect.payment.created.out", "data": []}
    ],
    "billing-collect.relationship-payment-invoice.create.in": [
        {
            "event": "billing-collect.relationship-payment-invoice.created.out",
            "data": [],
        },
        {"event": "billing-collect.create-payment-supplement.created.out", "data": {}}
        
    ],
    "billing-collect.payment-customer.add.in": [
        "billing-collect.payment-customer.added.out"
    ],
    "billing-collect.partial-payment.create.in": [
        {"event": "billing-collect.partial-payment.created.out", "data": []}
    ],
    "billing-collect.payment.disassociate.in": [
        {"event": "billing-collect.payment.disassociated.out", "data": []}
    ],
    "billing-collect.payment-invoice.disapply.in": [
        {"event": "billing-collect.payment-invoice.disciplined.out", "data": []}
    ],
    "ds-multipac.electronic-document.answer.out": [
        {"event": "billing-collect.postmarked.out", "data": ""}
    ],
    "billing-collect.document.cancellation.in": [
        {"event": "billing-collect.document.cancellation.out", "data": ""}
    ],
    "billing-collect.payment.debug.in": [
        {"event": "billing-collect.payment.debugged.out", "data": []}
    ],
    "billing-collect.invoice-promissory-note.create.in": [
        {"event": "billing-collect.invoice-promissory-note.created.out", "data": []}
    ],
    "billing-collect.invoice-promissory-note.update.in": [
        {"event": "billing-collect.invoice-promissory-note.updated.out", "data": []}
    ],
    "billing-collect.invoice-promissory-note.delete.in": [
        {"event": "billing-collect.invoice-promissory-note.deleted.out", "data": []}
    ],
    "billing-collect.invoice-changes.update.in": [
        "billing-collect.invoice-changes.updated.out"
    ],
    "billing-collect.contracts-changes.update.in": [
        {"event": "billing-collect.contracts-changes.updated.out", "data": ""}
    ],
    "billing-collect.document.set-uncollectible.in": [
        {"event": "billing-collect.document.set-uncollectible.out", "data": []}
    ],
    "billing-collect.postmarked.out": [
        {"event": "billing-collect.document.cancellation.out", "data": ""}
    ],
    "billing-collect.document.force-cancellation.in": [
        {"event": "billing-collect.document.force-cancellation.out", "data": ""}
    ],
    "billing-collect.invoices-batch.create.in": [
        {"event": "billing-collect.invoice.created.out", "data": ""},
        {"event": "billing-collect.invoice.created", "data": ""},
    ],
    "accounting.bankfeed-payment.created.out": [],
    "billing-collect.notification-identified-payments.create.in": [],
    "billing-collect.identified-payments.create.in": [
        {"event": "billing-collect.partial-payment.created.out", "data": []}
    ],
    "billing-collect.identified-payments.update.in": [
        {"event": "billing-collect.partial-payment.created.out", "data": []}
    ],
    "billing-collect.payment-batch.application.in": [
        {
            "event": "billing-collect.payment-batch-application.create.out",
            "data": [],
        }
    ],
    "billing-collect.invoice-request.create.in": [
        {"event": "billing-collect.invoice.created.out", "data": ""},
        {"event": "billing-collect.invoice.created", "data": ""},
        {"event": "negotiation.customers.create.in", "data": {}}
    ],
    "billing-collect.payment-record.create.in": [
        {"event": "billing-collect.payment-record.created", "data": {}},
    ],
    
    "billing-collect.create-payment-supplement.create.in": [
        {"event": "billing-collect.create-payment-supplement.created.out", "data": []}
    ],
    "billing-collect.split-payment.create.in": [
        {"event": "billing-collect.payment.created.out", "data": []}
    ],
    "billing-collect.bank-deposit.update.in": [
        {"event": "billing-collect.new-transfer-national.created", "data": None},
        {"event": "billing-collect.new-transfer-local.created", "data": None}
    ],
    "billing-collect.debug-payment.update.in": [
        {"event": "billing-collect.bank-deposit.update.out", "data": []}
    ],
    "billing-collect.edit-payment.update.in": [
        {"event": "billing-collect.payment.created.out", "data": []},
        {"event": "billing-collect.bank-deposit.update.out", "data": []},
    ],
    "billing-collect.payment-batch.validate.in": [
        {"event": "billing-collect.create-payment-supplement.created.out", "data": []}
    ],

    "billing-collect.payment-record.notify.in": [],
    "billing-collect.send-payment-supplement-from-pue-invoice.create.in": [
        {"event": "billing-collect.create-payment-supplement.created.out", "data": []}
    ],
    "negotiation.integration-request.response.out":[
        {"event": "billing-collect.invoice.created.out", "data": ""}
    ]
}
