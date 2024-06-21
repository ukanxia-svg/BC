from ..base_repository import BaseRepository

class FlatFeesRepository(BaseRepository):
    def __init__(self, model, session) -> None:
        super().__init__(model, session)
        self.session_manager = session

    def insert(self, data):
        self.session_manager.session.add(data)