import json
from domain.utils.constants import Order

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
        fields = {}
        if query:
            fields = json.loads(query)
        fields["_id"] = 0
        return fields
    
    
    def get_filters(self, filters):
        for item in filters:
            value = item.value.strip()
            if value.isdigit():
                value = int(value)
            filter = {item.field: value}
        
        return filter
    

    def get_list(self, name_collection, query, filter, pagination, order:Order = Order.ASC):
        pipeline = [] 
        
        if filter:
            pipeline.append(
                {
                    "$match" : self.get_filters(filter)
                }
            )
        
        if pagination.field_order:
            pipeline.append({"$sort" : {pagination.field_order: order.value}})
        
        pipeline.append({"$project": self.get_include_field(query)})

        pipeline.append({
                "$group": {
                    "_id": None,
                    "postCount": {"$sum": 1},
                    "results": {"$push": "$$ROOT"},
                }
            })

        pipeline.append({
                "$project": {
                    "total": "$postCount",
                    "results": {"$slice": ["$results", pagination.page , pagination.max_rows]},
                }
            })
        

        result = self.db[name_collection].aggregate(pipeline)
        list = result.try_next()
        return list