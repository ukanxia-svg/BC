

class FeatureUseCase:
    def __init__(self, repository):
        self._repo = repository
        self._cache: dict[str, bool] = {}

    def is_enabled(self, flag_key: str, refresh: bool = False) -> bool:
        """
        Retorna True si la flag existe y está habilitada.
        Usa cache a menos que refresh=True.
        """
        if not refresh and flag_key in self._cache:
            return self._cache[flag_key]

        doc = self._repo.get_flag(flag_key)
        enabled = bool(doc and doc.get("enabled", False))
        self._cache[flag_key] = enabled
        return enabled
    
    def create_feature(self, flag: dict):
        return self._repo.create_or_update(flag)

    def list_flags(self) -> dict[str, bool]:
        """
        Devuelve todas las flags con su estado.
        """
        docs = self._repo.list()
        return {d["_id"]: bool(d.get("enabled", False)) for d in docs}

    def reload(self):
        """Limpia el cache para recargar en la próxima llamada."""
        self._cache.clear()

    def get_flag_data(self, flag_key: str) -> dict:
        """
        Recupera el documento completo de una flag desde el repositorio.
        No utiliza cache.
        """
        flag_data = self._repo.get_flag(flag_key)
        if not flag_data:
            raise ValueError(f"Flag '{flag_key}' no encontrada.")
        return flag_data
