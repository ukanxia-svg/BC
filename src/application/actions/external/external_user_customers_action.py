import pendulum
from result import Err, Ok
from application.actions.custom_action import register_action
from domain.repositories.external.external_user_customers_repository import ExternalUserCustomersRepository
from domain.utils.constants import TZ
from infrastructure.utils.array import array_diff
from infrastructure.utils.dynamo import DynamoItem


@register_action("billing-collect.payments-ext-user-customers.list.in")
def get_external_users_customers(data, context):    
    external_user_customers_repository = ExternalUserCustomersRepository()
        
    filter = {}
    key = { "user_id": data.get("user_id") }
    
    if data.get("customer_id"):
        filter["customer_id"] = data["customer_id"]
    
    options = {}
    
    if data.get("limit"):
        options["limit"] = data.get("limit")
        
    if data.get("cursor"):
        options["cursor"] = DynamoItem.from_dict(data.get("cursor"))
    
    items = external_user_customers_repository.find(key, filter, None, options)
    
    return Ok(items)

@register_action("billing-collect.payments-ext-user-customers.create.in")
def create_user_customers_for_external_payments(data, context):
    external_user_customers_repository = ExternalUserCustomersRepository()
    
    item_exists = external_user_customers_repository.find(
        filters={
            "user_id": data["user_id"],
            "customer_id": data["customer_id"]
        },
        projection_fields=["user_id", "customer_id"]
    )
    
    if item_exists:
        return Err("User customer already exists")
    
    row = external_user_customers_repository.create({
        "user_id": data["user_id"],
        "customer_id": data["customer_id"],
        "created_at": data["created_at"],
        "created_by": data["created_by"],
    })
    
    return Ok(row)

@register_action("billing-collect.payments-ext-user-customers.assign.in")
def assign_external_user_customers(data, context):
    external_user_customers_repository = ExternalUserCustomersRepository()
    current_resp = external_user_customers_repository.find({ "user_id": data["user_id"] })
    current_items = current_resp.get("items", []) if isinstance(current_resp, dict) else []
    payload = data.get("items", [])
    user_id = data["user_id"]

    existing = {(cu["user_id"], cu["customer_id"]) for cu in current_items}
    incoming = {(user_id, it["customer_id"]) for it in payload}
    
    if existing == incoming:
        return Ok({
            "items": []
        })

    deleted_items = []
    created_items = []

    to_create_keys = incoming - existing

    to_create = [
        {
            **it,
            "user_id":    user_id,
            "created_at": pendulum.now(tz=TZ),
            "created_by": context.get("email", "develop@kodevox.com"),
        }
        for it in payload
        if (user_id, it["customer_id"]) in to_create_keys
    ]

    to_delete = [
        {
            "user_id":     user_id,
            "customer_id": cust_id,
        }
        for (_, cust_id) in existing - incoming
    ]
    
    print("to_create", to_create)
    
    if to_create:
        created_items = external_user_customers_repository.create_many(to_create)
    
    if to_delete:
        deleted_items = external_user_customers_repository.batch_delete(to_delete)
    
    print("deleted_items", deleted_items)
    print("created_items", created_items)

    return Ok({
        "created": created_items,
        "deleted": deleted_items,
    })
