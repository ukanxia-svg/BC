from typing import List
from domain.entities.companies.subsidiary import Subsidiaries, SubsidiaryAdress
from domain.repositories.base_repository import BaseRepository
from sqlalchemy import MetaData, select, update
from domain.utils.status_enums import Generico

from typing import List, Optional
from domain.entities.companies.subsidiary import Subsidiaries
from domain.entities.catalogs.object_status import ObjectStatus

class SubsidiariesRepository(BaseRepository):
    def __init__(self, model, session):
        super().__init__(model, session)
        self.metadata = MetaData()
        self.session_manager = session

    def subsidiary_add(self,subsidiary: Subsidiaries):
        self.session_manager.session.add(subsidiary)
        self.session_manager.session.flush()

    def subsidiary_update(self, subsidiary: Subsidiaries):
        query = update(Subsidiaries).where(Subsidiaries.subsidiary_id == subsidiary.subsidiary_id).values(
            name=subsidiary.name,
            short_name=subsidiary.short_name,
            long_name=subsidiary.long_name,
            object_status_id=subsidiary.object_status_id,
            subsidiary_type_id=subsidiary.subsidiary_type_id,
            zip_code=subsidiary.zip_code,
            const_centre=subsidiary.const_centre,
            updated_by = subsidiary.updated_by,
            updated_at = subsidiary.updated_at,
            subsidiary_number = subsidiary.subsidiary_number
        )
        self.session_manager.session.execute(query)
        self.session_manager.session.flush()

    def get_subsidiary_zip_code(self,subsidiary_id):
        statement = select(Subsidiaries.zip_code).where(Subsidiaries.subsidiary_id == subsidiary_id)
        result = self.session_manager.session.execute(statement).first()
        return result[0]
        
    def subsidiary_address_add(self,subsidiary_address: SubsidiaryAdress):
            self.session_manager.session.add(subsidiary_address)
            self.session_manager.session.flush()

    def subsidiary_address_update(self, subsidiary_address: SubsidiaryAdress):
        query = update(SubsidiaryAdress).where(SubsidiaryAdress.subsidiary_address_id == subsidiary_address.subsidiary_address_id).values(
            name = subsidiary_address.name,
            short_name = subsidiary_address.short_name,
            long_name = subsidiary_address.long_name,
            subsidiary_id = subsidiary_address.subsidiary_id,
            object_status_id = subsidiary_address.object_status_id,
            updated_by = subsidiary_address.updated_by,
            updated_at = subsidiary_address.updated_at
        )
        self.session_manager.session.execute(query)
        self.session_manager.session.flush()
        
    def find_by_id(self, subsidiary_id: str) -> Subsidiaries:
        statement = select(Subsidiaries).where(Subsidiaries.subsidiary_id == subsidiary_id)
        result = self.session_manager.session.execute(statement).scalars().first()
        return result

    def list_subsidiaries(self, subsidiary_data: Optional[str] = None, subsidiary_type_id=None):
        query = (
            select(
                Subsidiaries
            )
            .where(
                Subsidiaries.object_status_id == Generico.ACTIVO.value
            )
            .order_by(Subsidiaries.name.asc())
        )
            
        if subsidiary_type_id:
            query = query.where(Subsidiaries.subsidiary_type_id == subsidiary_type_id)

        results = self.session_manager.session.exec(query).all()

        formatted_subsidiaries = {}
        for subsidiary_tuple in results:
            subsidiary = subsidiary_tuple[0]
            if subsidiary.subsidiary_id not in formatted_subsidiaries:
                formatted_subsidiary = {
                    "subsidiary_id": str(subsidiary.subsidiary_id),
                    "name": subsidiary.name,
                    "short_name": subsidiary.short_name,
                    "long_name": subsidiary.long_name,
                    "object_status_id": str(subsidiary.object_status_id),
                    "subsidiary_type_id": str(subsidiary.subsidiary_type_id),
                    "created_by": subsidiary.created_by,
                    "created_at": subsidiary.created_at,
                    "zip_code": subsidiary.zip_code,
                    "const_centre": subsidiary.const_centre
                }
                formatted_subsidiaries[subsidiary.subsidiary_id] = formatted_subsidiary

        return list(formatted_subsidiaries.values())


            