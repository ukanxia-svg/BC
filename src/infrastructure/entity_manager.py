from typing import Any
# from SqlModel import sesion

class EntityManager:
    def __init__(self, db):
        # self.db = db
        pass
    
    def __enter__(self):
        return self 
    
    def __exit__(self, type, value, traceback):
        # self.db.close()
        pass

    def save(self, data: any):
        print(f"Saving {data}...")
        # self.db.save(data)
    
    def get(self, id: str):
        print(f"Getting {id}...")
        # self.db.get(id)
        return {"id": id}