import json
from google.protobuf.json_format import MessageToDict
from result import Ok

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
        "has_customer"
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
    
    if data.get("given_name") or data.get("family_name"):
        filters["$or"] = []

    if data.get("given_name"):
        filters["$or"].append({
            "$contains": {
                "fields": ["given_name"],
                "value": data["given_name"]
            }
        })

    if data.get("family_name"):
        filters["$or"].append({
            "$contains": {
                "fields": ["family_name"],
                "value": data["family_name"]
            }
        })        
        
    result = external_users_repository.scan(
        filters=filters,
        projection_fields=["has_customer"],
        options={}
    )

    stats = {"true": 0}
    
    if result:
        stats["total"] = len(result["items"])
        
        for row in result["items"]:
            key = str(row["has_customer"]).lower()
            stats[key] = stats.get(key, 0) + 1

    return Ok(stats)
