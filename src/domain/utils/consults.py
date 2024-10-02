from domain.entities.catalogs.cat_status import CatStatus
from domain.entities.catalogs.cat_object import CatObjects

from sqlmodel import select

from domain.entities.catalogs.object_status import ObjectStatus

def get_object_status_id(object_name, status_name, repository):
    list = repository.list(
        select(ObjectStatus)
        .join(
            CatObjects, CatObjects.cat_object_id == ObjectStatus.cat_object_id
        )
        .join(CatStatus, CatStatus.cat_status_id == ObjectStatus.cat_status_id)
        .where(CatObjects.name == object_name)
        .where(CatStatus.name == status_name)
        .order_by(CatObjects.cat_object_id)
    )
    if list:
        return list[0].object_status_id
    return None