from sqlmodel import SQLModel

class CatStatusOutput(SQLModel):
    name: str|None 