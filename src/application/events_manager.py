DOMAIN_EVENTS = {
    "system-object-create-in": ["system-object-created"], 
    "billing-collect-payment-create-in": ["billing-collect-payment-created"],
    "billing-collect-payment-list-in": ["billing-collect-payment-list-out"], 
    "billing-collect.customer.list.in": ["billing-collect.customer.list.out"],
    "billing-collect-customer-search-in": ["billing-collect-customer-search-out"],
    "billing-collect.invoice.create.in" : [{
        "event": "billing-collect.invoice.created.out",
        "data" : ""
    }]
}
