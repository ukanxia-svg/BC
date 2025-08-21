from result import Ok
from distutils.util import strtobool

from application.actions.custom_action import register_action
from domain.constants.external_payments import ExternalUserTypes
from domain.repositories.external.external_users_repository import ExternalUsersRepository
from infrastructure.utils.dynamo import DynamoItem
from utils.constants import CONTAINS_OPERATOR


@register_action("billing-collect.payments-ext-users.list.in")
def list_external_users(data, context):
    external_users_repository = ExternalUsersRepository()
    filters = {}
    
    if "search" in data:
        search = data.get("search", "").strip()
        filters["$or"] = [
            {CONTAINS_OPERATOR: {"fields": ["given_name"], "value": search}},
            {CONTAINS_OPERATOR: {"fields": ["family_name"], "value": search}},
            {CONTAINS_OPERATOR: {"fields": ["full_name"], "value": search}},
            {CONTAINS_OPERATOR: {"fields": ["email"], "value": search}},
        ]
    
    if "user_type_id" in data:
        filters["user_type_id"] = {
            "$in": data["user_type_id"]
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

def _parse_has_customers(raw_has_customers):
    if isinstance(raw_has_customers, bool):
        return raw_has_customers
    if isinstance(raw_has_customers, str):
        has_customers_option = raw_has_customers.strip().lower()
        if has_customers_option in ("true", "false"):
            try:
                return bool(strtobool(has_customers_option))
            except ValueError:
                return False
    return None

def _build_search_filter(search):
    if not search:
        return None
    return [
        { CONTAINS_OPERATOR: { "fields": ["given_name"], "value": search } },
        { CONTAINS_OPERATOR: { "fields": ["family_name"], "value": search } },
        { CONTAINS_OPERATOR: { "fields": ["full_name"], "value": search } },
        { CONTAINS_OPERATOR: { "fields": ["email"], "value": search } },
    ]

@register_action("billing-collect.payments-ext-users-stats.get.in")
def get_external_users_stats(data, context):
    external_users_repository = ExternalUsersRepository()
    filters = {}

    search_filter = _build_search_filter(data.get("search"))
    if search_filter:
        filters["$or"] = search_filter

    has_customers = _parse_has_customers(data.get("has_customers"))
    if has_customers is not None:
        filters["has_customers"] = has_customers

    if "user_type_id" not in data:
        filters["user_type_id"] = {
            "$in": [
                ExternalUserTypes.CUSTOMER.value,
                ExternalUserTypes.REPRESENTATIVE.value,
            ]
        }

    if "subsidiary_id" in data:
        filters["subsidiary_id"] = data["subsidiary_id"]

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
