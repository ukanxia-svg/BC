# from typing import Optional
# from sqlmodel import Field, Relationship

# from ..base_entity import ModelBase
# from domain.utils.constants import SCHEMA_BILLING
# import uuid


# class CatWeeks(ModelBase, table=True):
#     __tablename__ = "cat_weeks"
#     __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
#     __primary_key_name__ = "cat_week_type_id"
#     cat_week_type_id: Optional[uuid.UUID] = Field(default=None, primary_key=True)
#     cat_week_id: Optional[uuid.UUID] = Field(default=None)
#     year: Optional[str] = Field(default=None)