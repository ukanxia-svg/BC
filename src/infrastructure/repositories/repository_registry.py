from domain.entity_config import REPOSITORY_MAP


class RepositoryDirector:
    def __init__(self, session):
        self.session = session

    def get(self, key: str):
        try:
            repo_class = REPOSITORY_MAP.get(key)
            return repo_class(self.session)
        except KeyError:
            raise Exception(f"Repository '{key}' not found in REPOSITORY_MAP.")

    def get_many(self, keys: list[str]):
        repositories = {}

        for key in keys:
            repositories[key] = self.get(key)
        
        return repositories
