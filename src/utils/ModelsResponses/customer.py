from sqlmodel import SQLModel

class CustomerOutput(SQLModel):
    name: str|None
    short_name: str|None
