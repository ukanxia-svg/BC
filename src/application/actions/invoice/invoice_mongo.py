import json
import pendulum
from result import Ok

from application.events_manager import DOMAIN_EVENTS
from domain.utils.constants import SCHEMA_BILLING_MONGO, TZ
from application.actions.custom_action import register_action
from infrastructure.no_sql_session import NoSQLSessionManager
from domain.repositories.mongo.mongo_manager import MongoManger


@register_action("billing-collect.invoice_in_stand_by.in")
def send_xml(data, context):
    event = context.event
    with NoSQLSessionManager(SCHEMA_BILLING_MONGO) as session:
       repository_nosql = MongoManger(session)
       query = context.query
       filters = eval(json.loads(query))

       projection = {"date":0}

       events_data = repository_nosql.find_list_by_filter(filters, "xml", projection)

       DOMAIN_EVENTS[event] = events_data
    return Ok("Invoices send")


def insert_xml_into_mongo(xml_data, context= None):
    
    with NoSQLSessionManager(SCHEMA_BILLING_MONGO) as session:
        repository_nosql = MongoManger(session)
        xml_data["date"] = pendulum.now(tz=TZ)
        xml_data["_id"] = xml_data["electronic_postmark"]["tracking_folio"]
        repository_nosql.insert_one("xml", xml_data)


