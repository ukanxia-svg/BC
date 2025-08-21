from domain.constants.external_payments import ExternalUserTypes

def is_customer_user(user_type: str) -> bool:
    match user_type:
        case ExternalUserTypes.CUSTOMER.value:
            return True
        case _:
            return False
        