from typing import List, Optional
import uuid
from pydantic import BaseModel
from sqlmodel import Field


class TrasladoCreditNote(BaseModel):
    cfdiImporte: str = Field(None, alias="cfdi_importe")
    cfdiBase: str = Field(None, alias="cfdi_base")
    cfdiTasaOCuota: str = Field(None, alias="cfdi_tasa_cuota")
    CodigoMultiple: str = Field(None, alias="cfdi_codigo_multiple")
    cfdiImpuesto: str = Field(None, alias="cfdi_impuesto")


class ImpuestosCreditNote(BaseModel):
    totalImpuestosTrasladados: str = Field(None, alias="total_impuestos_trasladados")
    codigoMultiple: str = Field(None, alias="codigo_multiple")
    traslado: Optional[List[TrasladoCreditNote]] = Field(default=[], alias="traslado")


class HeaderCreditNote(BaseModel):
    total: str = Field(None, alias="total")
    tipoDocumento: uuid.UUID = Field(
        primary_key=True, default=None, alias="tipo_documento"
    )
    tipo_cambio: str = Field(None, alias="tipo_cambio")
    subtotal: str = Field(None, alias="subtotal")
    observaciones: str = Field(None, alias="observaciones")
    moneda: str = Field(None, alias="moneda")
    procesoId: str = Field(None, alias="procesoId")
    iva: str = Field(None, alias="iva")
    sociedad: str = Field(None, alias="sociedad")
    ivapct: str = Field(None, alias="ivapct")
    cfdiTipoRelacion: str = Field(None, alias="cfdi_tipo_relacion")
    totaldeTrasladosImpLoc: str = Field(None, alias="total_traslados")
    totaldeRetencionesImpLoc: str = Field(None, alias="total_retenidos")
    cfdiFormaPago: str = Field(None, alias="cfdi_forma_pago")
    cfdiMetodoPago: str = Field(None, alias="cfdi_metodo_pago")
    id_direccion_emision: str = Field(None, alias="id_direccion_emision")
    regimen_fiscal_emisor: str = Field(None, alias="regimen_fiscal_emisor")
    lugar_expedicion: str = Field(None, alias="lugar_expedicion")
    num_cta_pago: str = Field(None, alias="num_cta_pago")
    impuestos: Optional[List[ImpuestosCreditNote]] = Field(
        default=[], alias="impuestos"
    )


class Domicilio(BaseModel):
    colonia: str = Field(None, alias="colonia")
    codigo_postal: str = Field(None, alias="codigo_postal")
    calle: str = Field(None, alias="calle")
    numero_exterior: str = Field(None, alias="numero_exterior")
    numero_interior: str = Field(None, alias="numero_interior")
    pais: str = Field(None, alias="pais")
    estado: str = Field(None, alias="estado")
    localidad: str = Field(None, alias="localidad")
    municipio: str = Field(None, alias="municipio")


class Client(BaseModel):
    name: str = Field(None, alias="nombre")
    short_name: str = Field(None, alias="nombre_comercial")
    rfc: str = Field(None, alias="rfc")
    email: str = Field(None, alias="email")
    idExterior: str = Field(None, alias="id_exterior")
    usocfdi_sat: str = Field(None, alias="uso_cfdi_sat")
    domicilio: Optional[List[Domicilio]] = Field(default=[], alias="domicilio")


class Emisor(BaseModel):
    ri: str = Field(None, alias="RI")


class Traslado(BaseModel):
    cfdiTipoFactor: str = Field(None, alias="cfdi_tipo_factor")
    cfdiImpuesto: str = Field(None, alias="cfdi_impuesto")
    cfdiBase: str = Field(None, alias="cfdi_base")
    cfdiImporte: str = Field(None, alias="cfdi_importe")
    cfdiTasaOCuota: str = Field(None, alias="cfdi_tasa_cuota")
    codigoMultiple: str = Field(None, alias="codigo_multiple")


class BodyCreditNote(BaseModel):
    comentario: str = Field(None, alias="comentario")
    descripcion: str = Field(None, alias="descripcion")
    cfdiClaveUnidad: str = Field(None, alias="cfdi_clave_unidad")
    cfdiClaveProdServ: str = Field(None, alias="cfdi_clave_prod_serv")
    u_x0020_de_x0020_M: str = Field(None, alias="U_x0020_de_x0020_M")
    renglon: str = Field(None, alias="renglon")
    precio_unitario: str = Field(None, alias="precio_unitario")
    cantidad: str = Field(None, alias="cantidad")
    concepto: str = Field(None, alias="concepto")
    importe: str = Field(None, alias="importe")
    traslado: Optional[List[Traslado]] = Field(None, alias="traslado")


class CfdiRelacionado(BaseModel):
    cfdiUUID: str = Field(None, alias="cfdi_UUID")
    codigoMultiple: str = Field(None, alias="codigo_multiple")


class XmlSetCreditNote(BaseModel):
    header: Optional[HeaderCreditNote] = Field(None, alias="header")
    client: Optional[Client] = Field(None, alias="client")
    emisor: Optional[Emisor] = Field(None, alias="emisor")
    body: Optional[Traslado] = Field(None, alias="body")
    cfdiRelacionado: Optional[CfdiRelacionado] = Field(None, alias="cfdi_relacionado")
