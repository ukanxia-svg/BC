from ds_models.operations_handler.generic import CreateOperation, UpdateOperation
from pendulum import now
from domain.entities.companies.subsidiary import Subsidiaries

class SubsidiaryCreateOperation(CreateOperation):
    entity_class = Subsidiaries

class SubsidiaryUpdateOperation(UpdateOperation):
    entity_class = Subsidiaries
    fields = (
        "name",
        "short_name",
        "long_name",
        "object_status_id",
        "subsidiary_type_id",
        "zip_code",
        "const_centre",
        "cat_country_id",
        "cat_state_id",
    )