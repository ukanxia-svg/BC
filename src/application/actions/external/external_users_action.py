from result import Ok
from distutils.util import strtobool

from application.actions.custom_action import register_action
from domain.repositories.external.external_users_repository import ExternalUsersRepository
from infrastructure.utils.dynamo import DynamoFilterBuilder, DynamoItem


@register_action("billing-collect.payments-ext-users.list.in")
def list_external_users(data, context):
    external_users_repository = ExternalUsersRepository()
    
    filters = {
        "$or": [
            { "$contains": { "fields": ["given_name"], "value": data.get("search") } },
            { "$contains": { "fields": ["family_name"], "value": data.get("search") } },
            { "$contains": { "fields": ["full_name"], "value": data.get("search") } },
            { "$contains": { "fields": ["email"], "value": data.get("search") } },
        ]
    }
    
    print("list_external_users_data", data)
    
    if "has_customers" in data:
        raw = data["has_customers"]
        if isinstance(raw, str):
            try:
                has_customers = bool(strtobool(raw))
            except ValueError:
                has_customers = False
        else:
            has_customers = bool(raw)
        
        filters["has_customers"] = has_customers
        
    print("list_external_users", filters)
        
    fields = [
        "full_name",
        "family_name",
        "given_name",
        "created_at",
        "created_by",
        "user_type_id",
        "user_id",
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
        filters = {
            "$or": [
                { "$contains": { "fields": ["given_name"], "value": data.get("search") } },
                { "$contains": { "fields": ["family_name"], "value": data.get("search") } },
                { "$contains": { "fields": ["full_name"], "value": data.get("search") } },
                { "$contains": { "fields": ["email"], "value": data.get("search") } },
            ]
        }
        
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
        "user_id": data["user_id"]
    })

    return Ok(result)
