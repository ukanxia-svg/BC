import math
from result import Err, Ok
from application.actions.custom_action import register_action
from domain.repositories.customer.customers import CustomerRepository
from domain.repositories.external.external_user_customers_repository import ExternalUserCustomersRepository
from infrastructure.utils.context import convert_context_pagination_to_dict
from infrastructure.session_manager import SessionManager
from infrastructure.utils.pagination import create_pagination_dict

@register_action("billing-collect.payments-ext-customers.list.in")
def list_customers_for_external_payments(data, context):
    print('list_customers_for_external_payments', context)
    with SessionManager() as session:
        customers_repository = CustomerRepository(session)
        
        pagination  = convert_context_pagination_to_dict(context.get("pagination"))
        
        filter = {
            "object_status_ids": [
                "01905186-4fed-7080-aeee-9c71a939f69a",
                "01905186-4fed-7478-807c-2f5e35522279",
            ]
        }
        
        if data.get("subsidiary_id"):
            filter["subsidiary_id"] = data["subsidiary_id"]
            
        if data.get("object_status_id"):
            filter["object_status_id"] = data["object_status_id"]
                    
        page = pagination.get("page", 1)
        max_rows = pagination.get("max_rows", 10)
        count = customers_repository.get_customer_count(data["search"], filter)
                
        result = customers_repository.searh_customers_for_external_payments(data["search"], filter, pagination)
        
        return Ok(create_pagination_dict(page, max_rows, count, result))
    
@register_action("billing-collect.payments-ext-customers-stats.get.in")
def get_customers_stats_for_external_payments(data, context):
    with SessionManager() as session:
        customers_repository = CustomerRepository(session)
        
        filter = {}
        
        if data.get("search"):
            filter["search"] = data["search"]
        
        if data.get("subsidiary_id"):
            filter["subsidiary_id"] = data["subsidiary_id"]
            
        filter["object_status_ids"] = data.get("object_status_ids", [
            "01905186-4fed-7080-aeee-9c71a939f69a",
            "01905186-4fed-7478-807c-2f5e35522279",
        ])
                    
        result = customers_repository.get_customer_stats(filter)
        
        stats = {}
        
        if result:
            stats["total"] = result[0]["total"]
            for row in result:
                stats[str(row["object_status_id"])] = row["count"]
        
        return Ok(stats)
    
@register_action("billing-collect.payments-ext-user-customer.create.in")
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
