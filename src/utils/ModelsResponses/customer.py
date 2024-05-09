from sqlmodel import SQLModel

class CustomerOutput(SQLModel):
    name: str
    short_name: str|None
