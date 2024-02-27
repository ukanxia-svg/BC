from typing import Optional
from sqlmodel import Field, SQLModel
from datetime import datetime
import uuid


class ModelBase(SQLModel):
    created_by: Optional[str] = Field(default=None, max_length=150)
    created_at: Optional[datetime] = Field(default_factory=datetime.utcnow)
    updated_by: Optional[str] = Field(default=None, max_length=150)
    updated_at: Optional[datetime] = Field(default_factory=datetime.utcnow)
