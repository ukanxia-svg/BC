class BaseRepository:
    def __init__(self, model, session):
        self.session = session
        self.model = model

    def add(self, entity):
        self.session.add(entity)

    def get_by_id(self, entity_id, primary_key="id"):
        entity = (
            self.session.query(self.model)
            .filter(getattr(self.model, primary_key) == entity_id)
            .first()
        )
        if entity:
            self.session.refresh(entity)
        return entity

    def update(self, entity):
        self.session.merge(entity)

    def delete(self, entity):
        self.session.delete(entity)

    def list_all(self):
        return self.session.query(self.model).all()

    def find_by(self, **kwargs):
        query = self.session.query(self.model)
        for attr, value in kwargs.items():
            attribute = getattr(self.model, attr, None)
            if attribute is not None:
                query = query.filter(attribute == value)
            else:
                raise ValueError(
                    f"Atributo '{attr}' no encontrado en el modelo '{self.model.__name__}'."
                )
        return query.all()

    def find_by_name(self, name):
        return self.session.query(self.model).filter(self.model.name == name).all()

    def exists(self, **kwargs):
        return self.session.query(
            self.session.query(self.model).filter_by(**kwargs).exists()
        ).scalar()
