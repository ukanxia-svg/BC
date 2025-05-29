from result import Ok
from distutils.util import strtobool

from application.actions.custom_action import register_action
from domain.constants.external_payments import ExternalUserTypes
from domain.repositories.external.external_users_repository import ExternalUsersRepository
from infrastructure.utils.dynamo import DynamoFilterBuilder, DynamoItem


@register_action("billing-collect.payments-ext-users.list.in")
def list_external_users(data, context):
    external_users_repository = ExternalUsersRepository()
    filters = {}
    
    print("aaaaaaargh", data)
    
    if "search" in data:
        search = data.get("search", "").strip()
        filters["$or"] = [
            {"$contains": {"fields": ["given_name"], "value": search}},
            {"$contains": {"fields": ["family_name"], "value": search}},
            {"$contains": {"fields": ["full_name"], "value": search}},
            {"$contains": {"fields": ["email"], "value": search}},
        ]
    
    if "cat_external_user_type_id" in data:
        filters["cat_external_user_type_id"] = {
            "$in": data["cat_external_user_type_id"]
        }
        
    raw_has_customers = data.get("has_customers")

    if raw_has_customers is not None and not (isinstance(raw_has_customers, str) and raw_has_customers.lower() == "null"):
        if isinstance(raw_has_customers, str):
            try:
                has_customers = bool(strtobool(raw_has_customers))
            except ValueError:
                has_customers = False
        else:
            has_customers = bool(raw_has_customers)
        filters["has_customers"] = has_customers
        
    print("list_external_users", filters)
        
    fields = [
        "full_name",
        "family_name",
        "given_name",
        "created_at",
        "created_by",
        "cat_external_user_type_id",
        "external_user_id",
        "object_status_id",
        "customer_id",
        "can_write",
        "can_read",
        "email",
        "has_customers"
    ]
    
    options = {}
    
    if data.get("limit"):
        options["limit"] = data.get("limit")
    
    if data.get("cursor"):
        options["cursor"] = DynamoItem.from_dict({
            "email": data.get("cursor")
        })
        
    result = external_users_repository.scan(
        filters=filters,
        projection_fields=fields,
        options=options
    )

    return Ok(result)

@register_action("billing-collect.payments-ext-users-stats.get.in")
def get_external_users_stats(data, context):
    external_users_repository = ExternalUsersRepository()
    
    filters = {}
    
    if data.get("search"):
        filters["$or"] = [
            { "$contains": { "fields": ["given_name"], "value": data.get("search") } },
            { "$contains": { "fields": ["family_name"], "value": data.get("search") } },
            { "$contains": { "fields": ["full_name"], "value": data.get("search") } },
            { "$contains": { "fields": ["email"], "value": data.get("search") } },
        ]
        
    raw_has_customers = data.get("has_customers")
    
    if isinstance(raw_has_customers, bool):
        filters["has_customers"] = raw_has_customers
        
    elif isinstance(raw_has_customers, str):
        has_customers_option = raw_has_customers.strip().lower()
        if has_customers_option in ("true", "false"):
            try:
                has_customers = bool(strtobool(has_customers_option))
            except ValueError:
                has_customers = False
            filters["has_customers"] = has_customers
            
    if "cat_external_user_type_id" not in data:
        filters["cat_external_user_type_id"] = {
            "$in": [
                    ExternalUserTypes.CUSTOMER.value,
                    ExternalUserTypes.REPRESENTATIVE.value,
            ]
        }
        
    if "subsidiary_id" in data:
        filters["subsidiary_id"] = data["subsidiary_id"]
        
    print("get_external_users_stats_filters:::::::", filters)
        
    result = external_users_repository.scan(
        filters=filters,
        projection_fields=["has_customers"],
        options={}
    )

    stats = {"withCustomers": 0, "withoutCustomers": 0}
    
    if result:
        stats["total"] = len(result["items"])
        
        for row in result["items"]:
            if row.get("has_customers"):
                stats["withCustomers"] += 1
            else:
                stats["withoutCustomers"] += 1

    return Ok(stats)

@register_action("billing-collect.payments-ext-users.get.in")
def get_external_user(data, context):
    external_users_repository = ExternalUsersRepository()
        
    result = external_users_repository.find_one({
        "external_user_id": data["external_user_id"]
    })

    return Ok(result)
