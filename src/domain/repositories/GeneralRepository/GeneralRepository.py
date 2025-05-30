from typing import TypeVar, Generic, Type, Optional, List
from sqlmodel import SQLModel, Session, select

T = TypeVar("T", bound=SQLModel)

class GeneralRepository(Generic[T]):
    def __init__(self, session: Session, model: Type[T] = None):
        self.model = model
        self.session = session

    def setSession(self, session: Session):
        self.session = session

    def setModel(self, model: Type[T]):
        self.model = model

    def create(self, obj_in: T) -> T:
        self.session.add(obj_in)
        return obj_in

    def get(self, id: int) -> Optional[T]:
        return self.session.get(self.model, id)

    def list(self) -> List[T]:
        statement = select(self.model)
        return self.session.exec(statement).all()

    def delete(self, id: int) -> None:
        obj = self.get(id)
        if obj:
            self.session.delete(obj)
            self.session.commit()
