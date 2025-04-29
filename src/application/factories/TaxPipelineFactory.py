
from application.services.pipeline.TaxPipeline import TaxPipeline
from domain.entities2.strategies.taxes.IEPSStrategy import IEPSStrategy
from domain.entities2.strategies.taxes.IVAStrategy import IVAStrategy
from domain.entities2.strategies.taxes.WithheldVATStrategy import WithheldVATStrategy
from domain.utils.constants import Subsidiaries


def build_pipeline(subsidiary_id: str) -> TaxPipeline:
    pipeline = TaxPipeline()

    if subsidiary_id == Subsidiaries.NACIONAL:
        pipeline.add_strategy(IEPSStrategy())
        pipeline.add_strategy(IVAStrategy())
        pipeline.add_strategy(WithheldVATStrategy())
        pipeline.execute()
    elif subsidiary_id == "GUATEMALA":
        pipeline.add_strategy(IVAStrategy())
        pipeline.add_strategy(IEPSStrategy())
        pipeline.add_strategy(WithheldVATStrategy())
        pipeline.execute()
    return pipeline
