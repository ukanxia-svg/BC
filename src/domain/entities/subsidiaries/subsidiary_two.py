from uuid import UUID, uuid4
from sqlmodel import Field
from domain.entities.base_entity import ModelBase
from domain.utils.constants import SCHEMA_BILLING


class SubsidiaryParametersTwo(ModelBase, table=True):
    """
    Parámetros de configuración por sucursal
    """
    __tablename__ = "subsidiary_parameters"
    __table_args__ = {"schema": SCHEMA_BILLING, "extend_existing": True}
    subsidiary_parameter_id: UUID = Field(
        default_factory=uuid4,
        primary_key=True,
        description="Identificador único del parámetro"
    )
    
    subsidiary_id: UUID = Field(
        nullable=False,
        description="ID de la sucursal"
    )
    
    is_modify_iva: bool = Field(
        default=False,
        nullable=False,
        description="Indicador sobre si se respeta la tasa de IVA del contrato (FALSE) o si se permite modificar en la facturación (TRUE)"
    )
