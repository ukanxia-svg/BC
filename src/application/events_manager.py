class DomainEvents:
    """Constantes para eventos del dominio."""
    
    # Eventos de salida más frecuentes
    INVOICE_CREATED_OUT = "billing-collect.invoice.created.out"
    INVOICE_CREATED = "billing-collect.invoice.created"
    PAYMENT_CREATED_OUT = "billing-collect.payment.created.out"
    CREDIT_NOTE_CREATED_OUT = "billing-collect.credit-note.created.out"
    PARTIAL_PAYMENT_CREATED_OUT = "billing-collect.partial-payment.created.out"
    PAYMENT_SUPPLEMENT_CREATED_OUT = "billing-collect.create-payment-supplement.created.out"
    DOCUMENT_CANCELLATION_OUT = "billing-collect.document.cancellation.out"
    BANK_DEPOSIT_UPDATE_OUT = "billing-collect.bank-deposit.update.out"
    CANCELLATION_DOCUMENT_CREATED = "billing-collect.cancellation-document.created"
    
    # Eventos de entrada
    INVOICE_CREATE_IN = "billing-collect.invoice.create.in"
    CREDIT_NOTE_CREATE_IN = "billing-collect.credit-note.create.in"
    PAYMENT_CREATE_IN = "billing-collect.payment.create.in"
    DOCUMENT_CANCELLATION_IN = "billing-collect.document.cancellation.in"
    OTHER_SALES_INVOICE_CREATE_IN = "sales.other_incomes.create.in"


DOMAIN_EVENTS = {
    DomainEvents.INVOICE_CREATE_IN: [
        {"event": DomainEvents.INVOICE_CREATED_OUT, "data": ""},
        DomainEvents.INVOICE_CREATED
    ],
    DomainEvents.CREDIT_NOTE_CREATE_IN: [
        {"event": DomainEvents.CREDIT_NOTE_CREATED_OUT, "data": ""},
        "billing-collect.credit-note.created",
        {"event": DomainEvents.OTHER_SALES_INVOICE_CREATE_IN, "data": ""},

    ],
    DomainEvents.PAYMENT_CREATE_IN: [
        {"event": DomainEvents.PAYMENT_CREATED_OUT, "data": []}
    ],
    "billing-collect.relationship-payment-invoice.create.in": [
        {
            "event": "billing-collect.relationship-payment-invoice.created.out",
            "data": [],
        },
        {"event": DomainEvents.PAYMENT_SUPPLEMENT_CREATED_OUT, "data": {}}
    ],
    "billing-collect.payment-customer.add.in": [
        "billing-collect.payment-customer.added.out"
    ],
    "billing-collect.partial-payment.create.in": [
        {"event": DomainEvents.PARTIAL_PAYMENT_CREATED_OUT, "data": []}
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
    DomainEvents.DOCUMENT_CANCELLATION_IN: [
        {"event": DomainEvents.DOCUMENT_CANCELLATION_OUT, "data": ""}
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
        {"event": DomainEvents.DOCUMENT_CANCELLATION_OUT, "data": ""}
    ],
    "billing-collect.document.force-cancellation.in": [
        {"event": "billing-collect.document.force-cancellation.out", "data": ""}
    ],
    "billing-collect.invoices-batch.create.in": [
        {"event": DomainEvents.INVOICE_CREATED_OUT, "data": ""},
        {"event": DomainEvents.INVOICE_CREATED, "data": ""},
    ],
    "accounting.bankfeed-payment.created.out": [],
    "billing-collect.notification-identified-payments.create.in": [],
    "billing-collect.identified-payments.create.in": [
        {"event": DomainEvents.PARTIAL_PAYMENT_CREATED_OUT, "data": []}
    ],
    "billing-collect.identified-payments.update.in": [
        {"event": DomainEvents.PARTIAL_PAYMENT_CREATED_OUT, "data": []}
    ],
    "billing-collect.payment-batch.application.in": [
        {
            "event": "billing-collect.payment-batch-application.create.out",
            "data": [],
        }
    ],
    "billing-collect.invoice-request.create.in": [
        {"event": DomainEvents.INVOICE_CREATED_OUT, "data": ""},
        {"event": DomainEvents.INVOICE_CREATED, "data": ""}
    ],
    "billing-collect.payment-record.create.in": [
        {"event": "billing-collect.payment-record.created", "data": {}},
    ],
    "billing-collect.create-payment-supplement.create.in": [
        {"event": DomainEvents.PAYMENT_SUPPLEMENT_CREATED_OUT, "data": []}
    ],
    "billing-collect.bank-deposit.update.in": [],
    "billing-collect.debug-payment.update.in": [
        {"event": "billing-collect.debug-payment-transfer.updated", "data": []}
    ],
    "billing-collect.edit-payment.update.in": [],
    "billing-collect.payment-batch.validate.in": [
        {"event": DomainEvents.PAYMENT_SUPPLEMENT_CREATED_OUT, "data": []}
    ],
    "billing-collect.payment-record.notify.in": [],
    "billing-collect.send-payment-supplement-from-pue-invoice.create.in": [
        {"event": "billing-collect.send-payment-supplement-from-pue-invoice.create.out", "data": []}
    ],
    "negotiation.integration-request.response.out": [
        {"event": DomainEvents.INVOICE_CREATED_OUT, "data": ""}
    ],
    "billing-collect.invoice-request-exchange.create.in":[
        {"event": DomainEvents.INVOICE_CREATED_OUT, "data": ""},
        {"event": DomainEvents.INVOICE_CREATED, "data": ""}
    ],
    "billing-collect.customer-associate-payment.update.in": [],
    "billing-collect.group-payment-supplement-by-payment.create.in": [
        {"event": "billing-collect.group-payment-supplement-by-payment.created.out", "data": []}
    ],
    "billing-collect.group-payment-supplement-by-customer.create.in": [
        {"event": "billing-collect.group-payment-supplement-by-payment.created.out", "data": []}
    ],
    "billing-collect.payment-manual-local.create.in": [
        {"event": "billing-collect.payment-manual-local.created", "data": []}
    ],
    "billing-collect.pending-proof-retention.notify.in": [
        {"event": None, "data": []}
    ],
    "billing-collect.notification-identified-payments.create.in":[],
    "billing-collect.receivable.status.update.in": [],
    "billing-collect.cancel_balance_to_documents.update.in": [
        {"event": "billing-collect.credit-note.created.out", "data": ""},
        "billing-collect.credit-note.created",
    ],
    "billing-collect.payment-supplement.updated-xml.in": [
        {"event": "billing-collect.payment-supplement.updated-supplement-for-resend.in", "data": []}
    ],
    "billing-collect.cancellation-document.create.in": [
        {"event": DomainEvents.CANCELLATION_DOCUMENT_CREATED, "data": []}
    ],
    "billing-collect.balance-documents-cancel.update.in": [
        {"event": DomainEvents.CANCELLATION_DOCUMENT_CREATED, "data": []}
    ],

}
