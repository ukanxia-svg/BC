from domain.entities.catalogs.cat_status import CatStatus
from domain.entities.catalogs.object_status import ObjectStatus
from domain.repositories.base_repository import BaseRepository
from domain.utils.query_builder import QueryBuilder
from sqlalchemy.inspection import inspect
from sqlalchemy import or_
from typing import get_origin

from typing import get_type_hints, get_args, Union


class SearchableRepository(BaseRepository):

    def add_conditions(self, builder, search_query):
        if search_query:
            search_conditions = []
            type_hints = get_type_hints(self.model)
            for field_name, field_type in type_hints.items():
                base_type = None
                if get_origin(field_type) is Union:
                    base_type = next(
                        (arg for arg in get_args(field_type) if arg is not type(None)),
                        None,
                    )
                elif isinstance(field_type, type):
                    base_type = field_type
                if base_type is str:
                    search_conditions.append(
                        getattr(self.model, field_name).ilike(f"%{search_query}%")
                    )
                elif get_origin(base_type) is tuple and any(
                    arg is str for arg in get_args(base_type)
                ):
                    search_conditions.append(
                        getattr(self.model, field_name).ilike(f"%{search_query}%")
                    )

            if search_conditions:
                builder.add_condition(or_(*search_conditions))
            else:
                print("No conditions added")

    def add_joins(self, builder):
        if "object_status_id" in inspect(self.model).attrs.keys():
            builder.add_join(
                ObjectStatus,
                self.model.object_status_id == ObjectStatus.object_status_id,
                is_outer=True,
            )
            builder.add_join(
                CatStatus,
                ObjectStatus.cat_status_id == CatStatus.cat_status_id,
                is_outer=True,
            )

    def perform_search(self, search_query):
        builder = QueryBuilder(self.model)
        self.add_joins(builder)
        self.add_conditions(builder, search_query)
        # Obtener todos los atributos del modelo
        model_attrs = inspect(self.model).attrs
        
        # Crear una lista de columnas excluyendo "object_status_id" y 'link_forma_de_pagos'
        model_columns = [
             getattr(self.model, attr.key)
             for attr in model_attrs
             if attr.key not in ["object_status_id", "link_forma_de_pagos", "link_moneda_sat", "link_metodo_de_pagos", "link_productos_servicios", "link_regimen_fiscales", "link_invoices_type"]
             ]
        
        # Agregar la columna adicional solo si "object_status_id" está presente en los atributos
        if "object_status_id" in model_attrs.keys():
             model_columns.append(CatStatus.name.label("object_status_id"))
             # Agregar las columnas al constructor del QueryBuilder
             builder.add_select_columns(*model_columns)


        query = builder.build()

        results = self.session.execute(query).mappings().all()

        return results

    def execute_query(self, query):
        return self.session.execute(query).fetchall()
