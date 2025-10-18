from enum import Enum, unique


@unique
class Facturas(Enum):
    PENDIENTE_DE_ENTREGA = (
        "01905186-4fee-7ba1-8ec8-404b54f2030b",
        "PENDIENTE DE ENTREGA",
    )
    EN_TRANSITO = ("01905186-4fef-7df6-ac0b-435efd5823c3", "EN TRANSITO")
    PENDIENTE_DE_PAGO = ("01905186-4fee-7300-89a0-3be98fa67dc8", "PENDIENTE DE PAGO")
    PAGADA = ("01905186-4fef-74aa-b57c-d7ecb9f20929", "PAGADA")
    CANCELADO = ("01905186-a604-7d83-a83e-57d97a90d9bb", "CANCELADO")
    PAGADA_PARCIALMENTE = (
        "01905186-4ff0-755f-b7a7-91e0d83e8bcd",
        "PAGADA PARCIALMENTE",
    )
    ENV_CANCELACION = ("01905186-4fed-7323-903e-9b08483d3a40", "ENV CANCELACION")
    SUSTITUCION = ("01905186-a603-7ac8-b17a-11454d04fdee", "SUSTITUCION")
    CANCELADA_POR_SUSTITUCION = (
        "01905186-4ff0-7a24-ab50-9c8a2b72e86d",
        "CANCELADA POR SUSTITUCION",
    )
    INCOBRABLE = ("24d17603-5c46-7de5-7063-951b400a0688", "INCOBRABLE")
    COBRABLE = ("24d17603-5c45-7de5-7063-951b400a0688", "COBRABLE")

    def __new__(cls, id, descripcion):
        obj = object.__new__(cls)
        obj._value_ = id
        obj.descripcion = descripcion
        return obj


@unique
class Pagos(Enum):
    PROYECTADO = ("01905186-4fee-7758-9615-3bcb8258e58e", "PROYECTADO")
    FACTURADO = ("01905186-a605-7703-ae53-e29ec2a1976e", "FACTURADO")
    CANCELADO_PARCIAL = ("01905186-a604-7211-b263-710a423fdcab", "CANCELADO PARCIAL")
    CANCELADO_TOTAL = ("01905186-4fee-7532-be0c-44dedaad28c4", "CANCELADO TOTAL")
    PAGADO_PARCIAL = ("01905186-4fef-73f5-9592-85a650883d39", "PAGADO PARCIAL")
    PAGADO_TOTAL = ("01905186-a602-74ea-9b68-598c47c80bfe", "PAGADO TOTAL")
    DESCUENTOS = ("01905186-a60a-778e-8b8f-966c68d3b15b", "DESCUENTOS")
    "GAVV"
    CREADO_COPAN = ("018ef37c-244c-7c98-9730-cd609b2e57ac", "CREADO")
    SIN_APLICAR_COPAN = ("018ef37c-426d-7221-a76b-45d3cdfcc882", "SIN APLICAR")
    PARCIALMENTE_APLICADO_COPAN = (
        "018ef37c-5798-7b8d-aa85-c643deb7bc01",
        "PARCIALMENTE APLICADO",
    )
    TOTALMENTE_APLICADO_COPAN = (
        "018ef37c-6af1-7c93-b664-c4561428bcb5",
        "TOTALMENTE APLICADO",
    )
    ASOCIADO_COPAN = (
        "018ef37d-828a-7207-af1f-0c3aaa54db39",
        "ASOCIADO",
    )
    CANCELADO_COPAN = "018ef37c-938e-7ad0-9528-50c28ead6377", "CANCELADO"

    def __new__(cls, id, descripcion):
        obj = object.__new__(cls)
        obj._value_ = id
        obj.descripcion = descripcion
        return obj


@unique
class PagosCopan(Enum):
    CREADO = ("018ef37c-244c-7c98-9730-cd609b2e57ac", "CREADO")
    SIN_APLICAR = ("018ef37c-426d-7221-a76b-45d3cdfcc882", "SIN APLICAR")
    PARCIALMENTE_APLICADO = (
        "018ef37c-5798-7b8d-aa85-c643deb7bc01",
        "PARCIALMENTE APLICADO",
    )
    TOTALMENTE_APLICADO = (
        "018ef37c-6af1-7c93-b664-c4561428bcb5",
        "TOTALMENTE APLICADO",
    )
    PAGARE_TOTALMENTE_APLICADO = (
        "018ef37c-8100-7d2c-972a-11df8274cd60",
        "TOTALMENTE APLICADO (PAGARE)",
    )
    CANCELADO = ("018ef37c-938e-7ad0-9528-50c28ead6377", "CANCELADO")
    ASOCIADO_EN_OTRA_ESTACION = (
        "018ef37c-a3e5-7f5d-9869-9d0fae207aa8",
        "ASOCIADO EN OTRA ESTACION",
    )
    EN_PRESTAMO = ("018ef37c-bbc4-7e24-a6a3-e8cd6ae8a7a3", "EN PRESTAMO")
    CANCELADO_POR_OTRO_DOCUMENTO = (
        "018ef37d-4cd3-76d8-8a30-b413506189f4",
        "CANCELADO POR OTRO DOCUMENTO",
    )
    DEPURADO = ("018ef37d-61ac-7ba3-8f28-3d2680364a76", "DEPURADO")
    NO_ASOCIADO = ("018ef37d-71de-7d2d-ad0e-33a925a765b2", "NO ASOCIADO")
    ASOCIADO = ("018ef37d-828a-7207-af1f-0c3aaa54db39", "ASOCIADO")
    PARCIALMENTE_TRANSFERIDO = (
        "018ef37d-a207-7169-8dc0-0c90a7ff5544",
        "PARCIALMENTE TRANSFERIDO",
    )
    TOTALMENTE_TRANSFERIDO = (
        "018ef37d-b626-7c71-8915-1a834a5cdcc0",
        "TOTALMENTE TRANSFERIDO",
    )
    UNA_SOLA_EXHIBICION = (
        "0190602d-88a2-7c03-b81f-3cd79c6b84e2",
        "UNA_SOLA_EXHIBICION",
    )
    UNA_SOLA_EXHIBICION = (
        "0190602d-88a2-7c03-b81f-3cd79c6b84e2",
        "UNA_SOLA_EXHIBICION",
    )

    def __new__(cls, id, descripcion):
        obj = object.__new__(cls)
        obj._value_ = id
        obj.descripcion = descripcion
        return obj


@unique
class NotasDeCredito(Enum):
    PENDIENTE_DE_RELACIONAR = (
        "01905186-4fee-7913-b4b4-c5e7047b1f16",
        "PENDIENTE DE RELACIONAR",
    )
    RELACIONADA = ("01905186-4fee-7c2a-bc31-69ce96109639", "RELACIONADA")
    CANCELADO = ("01905186-4fef-74f2-8912-787b5d224238", "CANCELADO")
    PARCIALMENTE_APLICADO = (
        "01905186-4fef-746f-96ba-dffe32e8adc8",
        "PARCIALMENTE APLICADO",
    )
    ENV_CANCELACION = ("01905186-4fee-7431-9ab9-cd34c389dfee", "ENV CANCELACION")
    PAGADO_PARCIALMENTE = (
        "01905186-4fed-7996-88e8-803b26c04b8b",
        "PAGADO PARCIALMENTE",
    )
    POR_APLICAR = ("01905186-a603-7811-9213-949b752b6b76", "POR APLICAR")
    PAGADO_TOTALMENTE = ("01905186-a603-7627-a2ef-ee4ee4e3950f", "PAGADO TOTALMENTE")

    def __new__(cls, id, descripcion):
        obj = object.__new__(cls)
        obj._value_ = id
        obj.descripcion = descripcion
        return obj


@unique
class Generico(Enum):
    INACTIVO = ("01905186-a603-73e8-b0ea-71a7c933178a", "INACTIVO")
    ACTIVO = ("01905186-4ff0-7041-93a3-404eff394ff9", "ACTIVO")

    def __new__(cls, id, descripcion):
        obj = object.__new__(cls)
        obj._value_ = id
        obj.descripcion = descripcion
        return obj

@unique
class StatusInvoiceRequest(Enum):
    PROCESADA = ("01905186-4fed-73b6-b336-fea44d4f4ae8", "PROCESADA")
    SOLICITADA = ("01905186-a60a-79a6-8161-4789e15fe120", "SOLICITADA")
    RECHAZADO = ("01905186-4ff0-71d6-aa80-b8dd0504bd8d", "RECHAZADO")
    CANCELADO = ("01905186-4fed-7614-afde-31a421bf4fa9", "CANCELADO")

    def __new__(cls, id, descripcion):
        obj = object.__new__(cls)
        obj._value_ = id
        obj.descripcion = descripcion
        return obj
@unique
class DocumentTypes(Enum):
    FACTURA = ("019051c3-b390-7e3a-bf88-1eb4b8bd424d",)
    NOTA_CREDITO = "019051c3-b390-7c16-b831-b7bd3c09d360"
    RECIBO = "019051c3-b390-706d-a25f-29a45cca9203"
    PAGO = "019051c3-b390-7982-b6e0-2707a9a42fc1"
    COMPLEMENTO_DE_PAGO = "019051c3-b390-7faf-a84d-78e713820ded"
    DOC_CANCEL = "019051c3-b390-79b9-87b8-ef32955ef5e8"
    CARGO_DIVERSO = "019051c3-b390-7fef-a84c-78e713820deb"
    COMPLEMENTO_IVA = "019051c3-b390-787b-a954-d7f8f3cec33f"
    N_CREDITO_SOCIO = "019051c3-b390-7a2d-a73c-088417e62314"
    DOC_CANCEL = "019051c3-b390-79b9-87b8-ef32955ef5e8"
    CARGO_DIVERSO = "019051c3-b390-7fef-a84c-78e713820deb"
    COMPLEMENTO_IVA = "019051c3-b390-787b-a954-d7f8f3cec33f"
    N_CREDITO_SOCIO = "019051c3-b390-7a2d-a73c-088417e62314"

    def __new__(cls, id):
        obj = object.__new__(cls)
        obj._value_ = id
        return obj


@unique
class FlatFeeStatus(Enum):
    ACTIVO = "01905186-4ff0-7187-813a-03e7eaa3e482"
    FACTURADO = "01905186-4fef-7459-be01-a3de30307799"

    def __new__(cls, id):
        obj = object.__new__(cls)
        obj._value_ = id
        return obj


class NotAir(Enum):
    ACTIVO = "f01c61a4-bff8-404a-b430-e49243204bda"
    PRODUCCION = "01903675-6604-75a2-83fa-4144aa9081d8"
    AJUSTE_INGRESOS = "01903675-9a3b-7e95-8357-8a9c8e56f6c3"
    INCIDENCIA_AIRE = "01903675-7bae-7971-a002-3df1f8c235f1"

    def __new__(cls, id):
        obj = object.__new__(cls)
        obj._value_ = id
        return obj


@unique
class PromissoryNote(Enum):
    PENDIENTE = ("01905186-4fee-7316-b2e3-05673d1437b8", "PENDIENTE")
    PARCIALMENTE = ("01905186-4ff0-7ece-84f3-65ab113a7ea7", "PARCIALMENTE")
    TOTALMENTE = ("01905186-a604-74f2-a939-01a45e19b64f", "TOTALMENTE")
    SALDADO = ("01905186-4ff0-7c46-8ff5-e4cb9fe41ac4", "SALDADO")
    ELIMINADO = ("0193e1a6-cc08-7f4c-aa02-6a175f538fd6", "ELIMINADO")

    def __new__(cls, id, descripcion):
        obj = object.__new__(cls)
        obj._value_ = id
        obj.descripcion = descripcion
        return obj


@unique
class StatusClient(Enum):
    ACTIVO = ("01905186-4fed-7080-aeee-9c71a939f69a", "ACTIVO")
    INACTIVO = ("01905186-4fed-7478-807c-2f5e35522279", "INACTIVO")
    CARTERA_VENCIDA = ("01905186-4fee-7af4-bb96-4383724d4f0e", "CARTERA VENCIDA")
    PROSPECTO = ("01905186-4fef-7bde-8192-64827ea08900", "PROSPECTO")

    def __new__(cls, id, descripcion):
        obj = object.__new__(cls)
        obj._value_ = id
        obj.descripcion = descripcion
        return obj


class StatusCustomerNames(Enum):
    ACTIVO = ("01905186-a60a-7293-9a3c-0b5c22cb80df", "ACTIVO")
    INACTIVO = ("01905186-4fee-72f5-81a2-edae093dd307", "INACTIVO")
    CREADO = ("01905186-a605-7e63-90a2-5522ea156b1b", "CREADO")
    AUTORIZADO = ("01905186-a604-7fef-b3ff-fa34268e516b", "AUTORIZADO")
    CANCELADO = ("01905186-a604-7442-957f-24e62fd31463", "CANCELADO")
    SOLICITADA = ("01905186-4fee-7439-b947-7225542c15b3", "SOLICITADA")

    def __new__(cls, id, descripcion):
        obj = object.__new__(cls)
        obj._value_ = id
        obj.descripcion = descripcion
        return obj


class CustomerAddressStatus(Enum):
    ACTIVO = ("01905186-4fef-7c1d-a5e5-d1038ed30fa5", "ACTIVO")
    AUTORIZADO = ("01905186-a604-796f-b0d4-6cd0f1948b8a", "AUTORIZADO")
    CANCELADO = ("01905186-a606-7ca2-989a-d7ae27672a4a", "CANCELADO")
    CREADO = ("01905186-4fef-7b8e-90f0-8a9f265c2995", "CREADO")
    INACTIVO = ("01905186-a604-731b-b525-00922d145cb7", "INACTIVO")
    SOLICITADA = ("01905186-a605-76ee-83fb-e4ebb517d3b5", "SOLICITADA")

    def __new__(cls, id, descripcion):
        obj = object.__new__(cls)
        obj._value_ = id
        obj.descripcion = descripcion
        return obj



@unique
class Taxes(Enum):
    EXENTO = ("01905718-6b15-74a1-af21-3b40e607b4dd", "EXENTO")
    IVA = ("018ef8ab-ad43-77a9-8b3d-d9c4536e50f9", "IVA")
    SIN_IVA = ("01905718-6b15-769a-8675-18b8d69e1d86", "SIN_IVA")
    RETENIDO = ("018ef8ab-ad43-7d2c-a3a7-860a065c77d2", "RETENIDO")
    IEPS = ("018fa26e-64d4-724c-b82a-364ff6ec3ee2", "IEPS")

    def __new__(cls, id, descripcion):
        obj = object.__new__(cls)
        obj._value_ = id
        obj.descripcion = descripcion
        return obj




@unique
class FormaPago(Enum):
    def __new__(cls, id, descripcion):
        obj = object.__new__(cls)
        obj._value_ = id
        obj.descripcion = descripcion
        return obj


    POR_DEFINIR = ("01905bd5-9693-7816-a1e3-21afa99842f8", "POR DEFINIR")


rfc_public = ("XAXX010101000", "XEXX010101000")


rfc_public = ("XAXX010101000", "XEXX010101000")


@unique
class StatusContracts(Enum):
    ACTIVO = ("01905186-a602-70fb-9f9c-5b30967102b0", "ACTIVO")

    def __new__(cls, id, descripcion):
        obj = object.__new__(cls)
        obj._value_ = id
        obj.descripcion = descripcion
        return obj




@unique
class Usocfdi(Enum):
    SIN_EFECTOS_FISCALES = (
        "01905be0-bdf1-76f1-87dc-07ff4d8ab268",
        "SIN_EFECTOS_FISCALES",
    )

    def __new__(cls, id, descripcion):
        obj = object.__new__(cls)
        obj._value_ = id
        obj.descripcion = descripcion
        return obj


@unique
class receivableReserva(Enum):
    INCOBRABLE_RESERVA = ("24d17603-5c4e-7de5-7063-951b400a0688", "INCOBRABLE_RESERVA")
    JURIDICO_RESERVA = ("24d17603-5c4c-7de5-7063-951b400a0688", "JURIDICO_RESERVA")
    AUDITORIA_RESERVA = ("24d17603-5c4a-7de5-7063-951b400a0688", "AUDITORIA_RESERVA")
    PCJ_RESERVA = ("24d17603-5c4b-7de5-7063-951b400a0688", "PCJ_RESERVA")

    def __new__(cls, id, descripcion):
        obj = object.__new__(cls)
        obj._value_ = id
        obj.descripcion = descripcion
        return obj
    
@unique
class debtBackReserva(Enum):
    COBRABLE = ("24d17603-5c45-7de5-7063-951b400a0688", "COBRABLE")
    AUDITORIA_LITIGIO = ("24d17603-5c47-7de5-7063-951b400a0688", "AUDITORIA_LITIGIO")
    SIN_EFECTOS_FISCALES = (
        "01905be0-bdf1-76f1-87dc-07ff4d8ab268",
        "SIN_EFECTOS_FISCALES",
    )

    def __new__(cls, id, descripcion):
        obj = object.__new__(cls)
        obj._value_ = id
        obj.descripcion = descripcion
        return obj


@unique
class receivableReserva(Enum):
    INCOBRABLE_RESERVA = ("24d17603-5c4e-7de5-7063-951b400a0688", "INCOBRABLE_RESERVA")
    JURIDICO_RESERVA = ("24d17603-5c4c-7de5-7063-951b400a0688", "JURIDICO_RESERVA")
    AUDITORIA_RESERVA = ("24d17603-5c4a-7de5-7063-951b400a0688", "AUDITORIA_RESERVA")
    PCJ_RESERVA = ("24d17603-5c4b-7de5-7063-951b400a0688", "PCJ_RESERVA")

    def __new__(cls, id, descripcion):
        obj = object.__new__(cls)
        obj._value_ = id
        obj.descripcion = descripcion
        return obj
    
@unique
class debtBackReserva(Enum):
    COBRABLE = ("24d17603-5c45-7de5-7063-951b400a0688", "COBRABLE")
    AUDITORIA_LITIGIO = ("24d17603-5c47-7de5-7063-951b400a0688", "AUDITORIA_LITIGIO")

    def __new__(cls, id, descripcion):
        obj = object.__new__(cls)
        obj._value_ = id
        obj.descripcion = descripcion
        return obj

@unique
class PaymentSupplementStatus(Enum):
    PENDIENTE_DE_TIMBRAR = ("01905186-4fee-7a3e-96bc-338b66096ad9", "PENDIENTE DE TIMBRAR")
    CANCELADO = ("01905186-4fee-7880-b092-aea66e0ff4ad", "CANCELADO")
    TIMBRADO = ("01905186-4fee-7060-b51d-28e074b97142", "TIMBRADO")
    AGRP_CANCELACION = ("01905186-4ff0-7b8b-8b8c-6a14cf0fd390", "AGRP CANCELACION")
    ERROR = ("01905186-a602-7f9e-bec8-b234bc4d0e64", "ERROR")
    CREADO = ("01905186-a602-7fd8-a83d-b42739a122bd", "CREADO")
    AGRUPADO = ("01905186-a603-7d07-9f0c-834419caf553", "AGRUPADO")
    DESASOCIADO = ("01905186-a604-7612-a5bf-8f757d8a65d2", "DESASOCIADO")
    EN_SUSTITUCION = ("01905186-a604-7219-a0ca-d46ede752daa", "EN SUSTITUCION")
    ENV_CANCELACION = ("01905186-a604-7fef-b610-f95eeff7c61e", "ENV CANCELACION")
    ENVIADO = ("01905186-a604-7b05-85f3-0150f6f750dc", "ENVIADO")

    def __new__(cls, id, descripcion):
        obj = object.__new__(cls)
        obj._value_ = id
        obj.descripcion = descripcion
        return obj
    
@unique
class TemplateContentType(Enum):
    DINAMICO = "0191a469-8735-7a38-9d90-40a8c12ea388"

    def __new__(cls, id):
        obj = object.__new__(cls)
        obj._value_ = id
        return obj
    

@unique
class CatInvoiceTypes(Enum):
    OTROS_INGRESOS = "019051c9-9f7c-799b-af91-a9f966b0e135"

    def __new__(cls, id):
        obj = object.__new__(cls)
        obj._value_ = id
        return obj
    
@unique
class Subjects(Enum):
    AFECTACION_DE_INGRESOS = "019083fa-7f82-760d-bc10-082e16060d6d"

    def __new__(cls, id):
        obj = object.__new__(cls)
        obj._value_ = id
        return obj

@unique
class ProfitabilityDestination(Enum):
    LOCALES = "0187b3f0-3a9a-7e60-8000-000000000001"

    def __new__(cls, id):
        obj = object.__new__(cls)
        obj._value_ = id
        return obj
    
@unique
class CampaignDetail(Enum):
    DEFAULT = "0187b3f0-3a9a-7e60-8000-000000000001"

    def __new__(cls, id):
        obj = object.__new__(cls)
        obj._value_ = id
        return obj