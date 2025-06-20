import json
from domain.utils.constants import PAGINATIONS_FIELDS, OPERATIONS, SCHEMA_BILLING
from infrastructure.no_sql_session import NoSQLSessionManager
from domain.utils.replace_to_str import to_uuid, convert_uuids_to_str
from bson import Binary
from bson.binary import STANDARD
from result import Ok
from domain.utils.response_message import OkMessage

class MongoManger:
    
    def __init__(self, session_manager) -> None:
        self.db = session_manager.db
    
    def insert_one(self, collection_name, data):
        self.db[collection_name].insert_one(data)
    
    def insert_many(self, collection_name, data):
        self.db[collection_name].insert_many(data)
    
    def find_list_by_filter(self, filter, collection_name, projection=None):
        return list(self.db[collection_name].find(filter, projection))
    
    def get_include_field(self, query):
        return {item:1 for item in query}
    
    def get_filters(self, filters):
        for item in filters:
            value = item.value.strip()
            if value.isdigit():
                value = int(value)
            if item.operator:
                filter = {item.field : { OPERATIONS[item.operator]:value}}
            else:
                filter = {item.field: value}
        return filter
    

    def get_list(self, name_collection, filter, pagination, query):
        pipeline = [] 
        
        if filter:
            pipeline.append(
                {
                    "$match" : self.get_filters(filter)
                }
            )
        
        if pagination.field_order:
            pipeline.append({"$sort" : {pagination.field_order:PAGINATIONS_FIELDS[pagination.order]}})
        
        if query and len(query) > 0:
            pipeline.append({"$project": self.get_include_field(query)})

        pipeline.append({
                "$group": {
                    "_id": None,
                    "postCount": {"$sum": 1},
                    "results": {"$push": "$$ROOT"},
                }
            })
        
        page = pagination.page if pagination.page else 0
        max_rows = pagination.max_rows if pagination.max_rows else 20

        pipeline.append({
                "$project": {
                    "total": "$postCount",
                    "results": {"$slice": ["$results", page , max_rows]},
                }
            })
        

        result = self.db[name_collection.strip('"')].aggregate(pipeline)
        list = result.try_next()
        return list
    
    #Funcion para guardar el Json en MongoDB
    def save_json_into_mongo(self, data_result):
        invoice_id = to_uuid(data_result[0]["invoice"][0]["invoice_id"]) 
        document = convert_uuids_to_str(data_result[0])
        document["_id"] = Binary.from_uuid(invoice_id, uuid_representation=STANDARD)
        self.insert_one("invoice_request", document)   
        return Ok(OkMessage.SUCCESSFUL_OPERATION.value)