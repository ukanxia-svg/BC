from typing import TypeVar, Generic, Type, Optional, List, Dict, Any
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
    
    def get_by(self, **filters) -> Optional[T]:
        """Busca un registro por cualquier campo"""
        statement = select(self.model)
        for field, value in filters.items():
            if hasattr(self.model, field):
                statement = statement.where(getattr(self.model, field) == value)
        return self.session.exec(statement).first()
    
    def update(self, obj: T) -> T:
        """Actualiza un objeto existente"""
        self.session.add(obj)
        return obj
    
    def update_by_id(self, id: int, **updates) -> Optional[T]:
        """Actualiza por ID"""
        obj = self.get(id)
        if obj:
            for field, value in updates.items():
                if hasattr(obj, field):
                    setattr(obj, field, value)
            self.session.add(obj)
            return obj
        return None
    
    def update_by(self, filters: Dict[str, Any], updates: Dict[str, Any]) -> Optional[T]:
        """Actualiza por cualquier campo"""
        obj = self.get_by(**filters)
        if obj:
            for field, value in updates.items():
                if hasattr(obj, field):
                    setattr(obj, field, value)
            self.session.add(obj)
            return obj
        return None

    def list(self) -> List[T]:
        statement = select(self.model)
        return self.session.exec(statement).all()

    def delete(self, id: int) -> None:
        obj = self.get(id)
        if obj:
            self.session.delete(obj)
    
    def delete_by(self, **filters) -> bool:
        """Elimina por cualquier campo"""
        obj = self.get_by(**filters)
        if obj:
            self.session.delete(obj)
            return True
        return False