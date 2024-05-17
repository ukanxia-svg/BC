from sqlmodel import SQLModel

class CatStatusByObjectOutput(SQLModel):
    object_status_id:str
    name: str|None
    status: str