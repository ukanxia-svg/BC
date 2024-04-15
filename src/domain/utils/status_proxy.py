from domain.utils.status_enums import Facturas, Pagos, NotasDeCredito, Generico


class StatusProxy:
    def __init__(self):
        self._enums = {
            "FACTURAS": Facturas,
            "PAGOS": Pagos,
            "NOTAS DE CREDITO": NotasDeCredito,
            "GENERICO": Generico,
        }

    def buscar_por_id(self, categoria, id):
        enum = self._enums.get(categoria.upper())
        if not enum:
            return "Categoría no encontrada."
        for item in enum:
            if item.value == id:
                return item.descripcion
        return "ID no encontrado en la categoría especificada."

    def buscar_por_nombre(self, categoria, nombre):
        enum = self._enums.get(categoria.upper())
        if not enum:
            return "Categoría no encontrada."
        for item in enum:
            if item.descripcion.upper() == nombre.upper():
                return item.value
        return "Nombre no encontrado en la categoría especificada."
