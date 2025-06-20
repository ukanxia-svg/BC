from json import loads
from result import Ok

from application.events_manager import DOMAIN_EVENTS
from application.actions.custom_action import register_action

@register_action("billing-collect.resend.documents.in")
def resend_documents(data, context):
    ids_of_request = eval(loads(context["query"]))
    domain_events_data = []
    for id in ids_of_request:
        domain_events_data.append(
            {"event":"integration.request.resend.in",
             "data":{
                "request_id":id
            }}
        )
    
    DOMAIN_EVENTS[context["event"]] = domain_events_data
    return Ok("Send documents")
        