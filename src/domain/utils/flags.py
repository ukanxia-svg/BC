from infrastructure.repositories.MongoFeatures.mongo_feature_repository import FeatureFlagRepository
from application.useCases.features.feature_use_case import FeatureUseCase
from domain.utils.constants import Features
from infrastructure.no_sql_session import NoSQLSessionManager
from domain.utils.constants import SCHEMA_BILLING_MONGO

def handle_flag(flag):
    with NoSQLSessionManager(SCHEMA_BILLING_MONGO) as session:
        flag_repo = FeatureFlagRepository(session.db)
        use_case_flag = FeatureUseCase(flag_repo)
        use_feature_flag = use_case_flag.is_enabled(flag)
        return use_feature_flag
    
def handle_variables(var_key):
    with NoSQLSessionManager(SCHEMA_BILLING_MONGO) as session:
        variable_repo = FeatureFlagRepository(session.db)
        use_case_variable = FeatureUseCase(variable_repo)
        use_feature_variable = use_case_variable.get_flag_data(var_key)
        return use_feature_variable
