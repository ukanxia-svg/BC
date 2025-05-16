from result import Ok
from application.actions.custom_action import register_action
from domain.repositories.external.external_user_customers_repository import ExternalUserCustomersRepository
from infrastructure.utils.array import array_diff
from infrastructure.utils.dynamo import DynamoItem


@register_action("billing-collect.payments-ext-user-customers.list.in")
def get_external_users_customers(data, context):    
    external_user_customers_repository = ExternalUserCustomersRepository()
        
    filter = {}
    key = { "user_id": data.get("user_id") }
    
    if data.get("customer_id"):
        filter["customer_id"] = data["customer_id"]
    
    fields = [
        "user_id",
        "customer_id",
        "avatar",
        "customer_short_name",
        "name",
    ]
    
    options = {}
    
    if data.get("limit"):
        options["limit"] = data.get("limit")
        
    if data.get("cursor"):
        options["cursor"] = DynamoItem.from_dict(data.get("cursor"))
    
    items = external_user_customers_repository.find(key, filter, fields, options)
    
    return Ok(items)

@register_action("billing-collect.payments-ext-user-customers.assign.in")
def assign_external_user_customers(data, context):
    external_user_customers_repository = ExternalUserCustomersRepository()
    
    current_customers_resp = external_user_customers_repository.find(
        { "user_id": data.get("user_id") },
    )
    current_items = current_customers_resp.get("items", []) if isinstance(current_customers_resp, dict) else []
    
    payload = data.get("items", [])
    user_id = data.get("user_id")
    
    new_items = [
        item for item in payload
        if not any(
            cu.get("user_id") == user_id and cu.get("customer_id") == item.get("customer_id")
            for cu in current_items
        )
    ]
    
    

    return Ok(new_items)
