
from application.services.pipeline.TaxPipeline import TaxPipeline
from domain.entities2.strategies.taxes.LocalWithheldTaxStrategy import LocalWithheldTaxStrategy
from domain.entities2.strategies.taxes.TotalAmountStrategy import TotalAmountStrategy
from domain.entities2.strategies.taxes.IEPSStrategy import IEPSStrategy
from domain.entities2.strategies.taxes.IVAStrategy import IVAStrategy
from domain.entities2.strategies.taxes.TaxeableBaseStrategy import TaxableBaseStrategy
from domain.entities2.strategies.taxes.WithheldVATStrategy import WithheldVATStrategy
from domain.utils.constants import Subsidiaries


def build_pipeline(subsidiary_id: str) -> TaxPipeline:
    pipeline = TaxPipeline()

    if subsidiary_id == Subsidiaries.NACIONAL.value:
        pipeline.add_strategy(TaxableBaseStrategy())
        pipeline.add_strategy(IEPSStrategy())
        pipeline.add_strategy(IVAStrategy())
        pipeline.add_strategy(WithheldVATStrategy())
        pipeline.add_strategy(LocalWithheldTaxStrategy())
        pipeline.add_strategy(TotalAmountStrategy())
    elif subsidiary_id == "GUATEMALA":
        pipeline.add_strategy(IVAStrategy())
        pipeline.add_strategy(IEPSStrategy())
        pipeline.add_strategy(WithheldVATStrategy())
    else:
        pipeline.add_strategy(TaxableBaseStrategy())
        pipeline.add_strategy(IEPSStrategy())
        pipeline.add_strategy(IVAStrategy())
        pipeline.add_strategy(WithheldVATStrategy())
        pipeline.add_strategy(LocalWithheldTaxStrategy())
        pipeline.add_strategy(TotalAmountStrategy())
    return pipeline
