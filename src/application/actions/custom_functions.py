from application.actions.custom_action import register_action


@register_action("billing-collect-get-payment-list")
def function1(data, context):
    print(data, context)
    pass
