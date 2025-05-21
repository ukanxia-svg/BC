import logging
import pendulum

from result import Err, Ok
from application.actions.custom_action import register_action
from domain.constants.external_payments import ExternalUserTypes
from domain.repositories.external.external_user_customers_repository import ExternalUserCustomersRepository
from domain.repositories.external.external_users_repository import ExternalUsersRepository
from domain.utils.constants import TZ
from infrastructure.utils.dynamo import DynamoItem

logger = logging.getLogger(__name__)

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
    
    return Ok({
        "items": items,
    })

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
    external_users_repository = ExternalUsersRepository()
    
    user = external_users_repository.find_one({"email": data["user_email"]})
    
    if not user:
        return Err("Usuario no encontrado")

    items = data.get("items", [])

    if user["user_type_id"] == ExternalUserTypes.CUSTOMER.value and len(items) > 1:
        return Err("Los clientes solo pueden tener un cliente asignado")

    external_user_customers_repository = ExternalUserCustomersRepository()
    current_items = external_user_customers_repository.find({"user_id": data["user_id"]})

    user_id = data["user_id"]

    existing = {(item["user_id"], item["customer_id"]) for item in current_items}
    incoming = {(user_id, item["customer_id"]) for item in items}
    
    if existing == incoming:
        logger.info("No changes detected")
        return Ok({"created": [], "deleted": [], "errors":  []})

    deleted_items = {"items": [], "errors": []}
    created_items = {"items": [], "errors": []}

    to_create_keys = incoming - existing

    to_create = [
        {
            **item,
            "user_id":    user_id,
            "created_at": pendulum.now(tz=TZ),
            "created_by": context.get("email", "develop@kodevox.com"),
        }
        for item in items
        if (user_id, item["customer_id"]) in to_create_keys
    ]

    to_delete = [
        {
            "user_id":     user_id,
            "customer_id": cust_id,
        }
        for (_, cust_id) in existing - incoming
    ]


    if len(to_create) > 0:
        created_items = external_user_customers_repository.create_many(to_create)
    
    if len(to_delete) > 0:
        deleted_items = external_user_customers_repository.delete_many(to_delete)
        
    errors = []    
    
    if isinstance(created_items, dict) and created_items.get("errors"):
        errors.extend(created_items["errors"])
    
    if isinstance(deleted_items, dict) and deleted_items.get("errors"):
        errors.extend(deleted_items["errors"])

    user_customers = external_user_customers_repository.find(
        key={"user_id": user_id},
        filter={},
        projection_fields=["user_id", "customer_id"]
    )

    external_users_repository.update_item(
        key={"email": data["user_email"]},
        data={
            "has_customers": len(user_customers) > 0,
        }
    )

    return Ok({
        "created": created_items["items"],
        "deleted": deleted_items["items"],
        "errors":  errors,
    })

@register_action("billing-collect.payments-ext-user-customers.assigned")
def assigned_external_user_customers(data, context):
    print("assigned_external_user_customers", data, context)
    
    return Ok("Ok")