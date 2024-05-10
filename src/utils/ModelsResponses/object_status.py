import uuid
from sqlmodel import SQLModel

from utils.ModelsResponses.cat_status import CatStatusOutput

class ObjectStatusOutput(SQLModel):
    cat_status: CatStatusOutput