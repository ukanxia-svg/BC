from sqlmodel import SQLModel

class CustomerOutput(SQLModel):
    name: str
