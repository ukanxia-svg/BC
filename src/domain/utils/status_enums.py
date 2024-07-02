from enum import Enum, unique


@unique
class Facturas(Enum):
    PENDIENTE_DE_ENTREGA = (
        "c62fa341-b45c-425f-b023-1e89a56d6b76",
        "PENDIENTE DE ENTREGA",
    )
    EN_TRANSITO = ("219f527d-e27a-4453-bd06-8bf12fa04e39", "EN TRANSITO")
    PENDIENTE_DE_PAGO = ("89a35c35-ce32-4743-8783-f4ffd24bcdd2", "PENDIENTE DE PAGO")
    PAGADA = ("4dde4c7a-5779-44f6-a92b-1258c2b28d6d", "PAGADA")
    CANCELADO = ("d608e606-1a09-4a92-92d9-d31c0c3e6b40", "CANCELADO")
    PAGADA_PARCIALMENTE = (
        "6ca952f5-7472-423b-a231-c610a909cf51",
        "PAGADA PARCIALMENTE",
    )
    ENV_CANCELACION = ("c92e7fd4-7b73-450d-a583-36ee6e7aa7dc", "ENV CANCELACION")
    SUSTITUCION = ("f1fbf235-9687-444d-9460-c29418475509", "SUSTITUCION")
    CANCELADA_POR_SUSTITUCION = (
        "2aa991da-aa95-4035-bf01-358a82480590",
        "CANCELADA POR SUSTITUCION",
    )

    def __new__(cls, id, descripcion):
        obj = object.__new__(cls)
        obj._value_ = id
        obj.descripcion = descripcion
        return obj


@unique
class Pagos(Enum):
    PROYECTADO = ("df459210-c83b-4025-ad1e-0aad16de5fee", "PROYECTADO")
    FACTURADO = ("fe4dda0c-4d66-4319-8736-47a4811cd9b5", "FACTURADO")
    CANCELADO_PARCIAL = ("6cb8ca38-c92d-4c8f-956d-b32f736633db", "CANCELADO PARCIAL")
    CANCELADO_TOTAL = ("501b38a7-c42a-49f0-af6a-48d266cd5ce4", "CANCELADO TOTAL")
    PAGADO_PARCIAL = ("cec97987-ac1d-42dd-82ed-c9eda74fdd5b", "PAGADO PARCIAL")
    PAGADO_TOTAL = ("3ec334eb-c13e-4fb7-be56-821f6cb98f53", "PAGADO TOTAL")
    DESCUENTOS = ("9ecbe94d-c83c-417b-8823-54c4fa4ac981", "DESCUENTOS")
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
    ASOCIADO_COPAN = "018ef37d-828a-7207-af1f-0c3aaa54db39", "ASOCIADO"

    def __new__(cls, id, descripcion):
        obj = object.__new__(cls)
        obj._value_ = id
        obj.descripcion = descripcion
        return obj


@unique
class NotasDeCredito(Enum):
    PENDIENTE_DE_RELACIONAR = (
        "2751f9cf-790f-47f4-8545-b1e79b6b3d0a",
        "PENDIENTE DE RELACIONAR",
    )
    RELACIONADA = ("d0692322-7ddb-4fe7-a53a-eeb72105f7be", "RELACIONADA")
    CANCELADO = ("7ef7b079-73ad-4310-a632-8777b099faf9", "CANCELADO")
    PARCIALMENTE_APLICADO = (
        "4b53be52-9fb4-432e-918a-62920cf8cb14",
        "PARCIALMENTE APLICADO",
    )
    ENV_CANCELACION = ("4bad05fe-bc2a-4088-8353-44ca185f5c05", "ENV CANCELACION")
    PAGADO_PARCIALMENTE = (
        "68fa745f-cad9-42ac-b5bd-3ed01139e4f2",
        "PAGADO PARCIALMENTE",
    )
    POR_APLICAR = ("bf3b8507-1027-4b17-911e-2c6c0ad60638", "POR APLICAR")
    PAGADO_TOTALMENTE = ("687d0bd6-d0ba-4d84-951c-bdcc9d951c05", "PAGADO TOTALMENTE")

    def __new__(cls, id, descripcion):
        obj = object.__new__(cls)
        obj._value_ = id
        obj.descripcion = descripcion
        return obj


@unique
class Generico(Enum):
    INACTIVO = ("744deee0-304c-48c7-a21d-d2a9d6623813", "INACTIVO")
    ACTIVO = ("fa81c17a-8a85-4329-9b07-3612251ccfbf", "ACTIVO")

    def __new__(cls, id, descripcion):
        obj = object.__new__(cls)
        obj._value_ = id
        obj.descripcion = descripcion
        return obj


@unique
class DocumentTypes(Enum):
    FACTURA = ("b2f7834e-f9f0-4a3e-a8c5-5b5cd4295450",)
    NOTA_CREDITO = "24b38e50-44fc-41d6-ad36-93cc01d87fee"
    RECIBO = "47c6cc04-69cd-4018-9896-fdd97dee0bb7"
    PAGO = "efd90bf5-2f12-481e-9b4e-04b639285221"

    def __new__(cls, id):
        obj = object.__new__(cls)
        obj._value_ = id
        return obj


@unique
class FlatFee(Enum):
    ACTIVO = ("819800ff-bf03-4b7f-a714-0ce1a4c3793c",)

    def __new__(cls, id):
        obj = object.__new__(cls)
        obj._value_ = id
        return obj


@unique
class PromissoryNote(Enum):
    PENDIENTE = ("a7b45b7c-c9ce-445d-827f-26ee620933a3", "PENDIENTE")
    PARCIALMENTE = ("10722dff-83b7-4e0d-bb7b-12cc289d4d3c", "PARCIALMENTE")
    TOTALMENTE = ("b23d2b48-3531-451d-98bf-aab8dc354387", "TOTALMENTE")
    SALDADO = ("e8c04549-f3b8-44a7-b2ac-32fad1cf1656", "SALDADO")

    def __new__(cls, id, descripcion):
        obj = object.__new__(cls)
        obj._value_ = id
        obj.descripcion = descripcion
        return obj


@unique
class FlatFee(Enum):
    ACTIVO = ("819800ff-bf03-4b7f-a714-0ce1a4c3793c",)

    def __new__(cls, id):
        obj = object.__new__(cls)
        obj._value_ = id
        return obj


@unique
class PromissoryNote(Enum):
    PENDIENTE = ("a7b45b7c-c9ce-445d-827f-26ee620933a3", "PENDIENTE")
    PARCIALMENTE = ("10722dff-83b7-4e0d-bb7b-12cc289d4d3c", "PARCIALMENTE")
    TOTALMENTE = ("b23d2b48-3531-451d-98bf-aab8dc354387", "TOTALMENTE")
    SALDADO = ("e8c04549-f3b8-44a7-b2ac-32fad1cf1656", "SALDADO")

    def __new__(cls, id, descripcion):
        obj = object.__new__(cls)
        obj._value_ = id
        obj.descripcion = descripcion
        return obj
