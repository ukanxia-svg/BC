from typing import Optional
from sqlmodel import Field
from ..base_entity import ModelBase

import uuid


class CatCatalogoPaisesSat(ModelBase, table=True):
    __tablename__ = "cat_catalogo_paises_sat"
    __table_args__ = {"schema": "billing-collect", "extend_existing": True}
    __primary_key_name__ = "cat_pais_id"
    cat_pais_id: uuid.UUID = Field(default=None, primary_key=True)
    cat_catalogo_paises_sat: str = Field(max_length=252)
    name: str = Field(max_length=252)
    short_name: Optional[str] = Field(default=None, max_length=10)
    long_name: Optional[str] = Field(default=None, max_length=252)
    object_status_id: Optional[uuid.UUID]
    formato_codigo_postal: Optional[str] = Field(default=None, max_length=255)
    validacion_registro_identidad_tributaria: Optional[bool] = Field(default=None)
    agrupaciones: Optional[str] = Field(default=None, max_length=255)
