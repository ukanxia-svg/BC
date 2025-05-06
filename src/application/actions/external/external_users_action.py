import json
from google.protobuf.json_format import MessageToDict
from result import Ok

from application.actions.custom_action import register_action
from domain.repositories.external.external_users_repository import ExternalUsersRepository
from infrastructure.utils.dynamo import DynamoFilterBuilder, DynamoItem


@register_action("billing-collect.payments-ext-users.list.in")
def list_external_users(data, context):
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
        
    fields = [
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
    ]
    
    options = { "limit": data.get("limit", 10) }
    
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
