from ds_models.operations_handler.generic import CreateOperation, UpdateOperation
from pendulum import now
from domain.entities.catalogs.business_areas import BusinessAreaProductsRegister, BusinessAreas, CatBusinessAreasTypes, BusinessAreasProducts
from domain.entities.catalogs.subsidiary_companies import SubsidiaryCompanies, SubsidiaryCompanyBusiness
from domain.utils.constants import TZ


class BusinessAreasCreateOperation(CreateOperation):
    entity_class = BusinessAreas


class BusinessAreasUpdateOperation(UpdateOperation):
    entity_class = BusinessAreas
    fields = (
        "business_area_id",
        "name",
        "short_name",
        "description",
        "object_status_id",
        "cat_business_area_type_id",
    )

class CatBusinessAreaTypeCreateOperation(CreateOperation):
    entity_class = CatBusinessAreasTypes


class CatBusinessAreaTypeUpdateOperation(UpdateOperation):
    entity_class = CatBusinessAreasTypes
    fields = (
        "cat_business_area_type_id",
        "name",
        "short_name",
        "description",
        "object_status_id",
    )

class BusinessAreasProductsCreateOperation(CreateOperation):
    def get_repository_function_result(self, data, context):
        repository = self.repository_manager_class
        class_data = BusinessAreaProductsRegister(**data)

        for BusinessAreas_Product in class_data.BusinessAreas_products_ids:
            _BusinessAreas_Products = BusinessAreasProducts()
            _BusinessAreas_Products.business_area_product_id = BusinessAreas_Product.business_area_product_id
            _BusinessAreas_Products.business_area_id = class_data.BusinessAreas_products.business_area_id
            _BusinessAreas_Products.object_status_id = class_data.BusinessAreas_products.object_status_id
            _BusinessAreas_Products.product_id = str(BusinessAreas_Product.product_id)
            _BusinessAreas_Products.created_by=context.email
            _BusinessAreas_Products.created_at=now(tz=TZ)
            repository.insert(_BusinessAreas_Products)
            
        return data


class BusinessAreasProductsUpdateOperation(UpdateOperation):
    entity_class = BusinessAreasProducts
    fields = (
         "business_area_product_id",
        "business_area_id",
        "product_id",
        "object_status_id",
        "updated_at",
        "updated_by",
    )

