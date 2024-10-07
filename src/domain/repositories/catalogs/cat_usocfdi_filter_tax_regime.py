from sqlmodel import select
from domain.entities.catalogs.cat_regimenfiscal_sat import CatRegimenfiscalSat
from domain.entities.catalogs.cat_regimenfiscal_usocfdi_sat import RegimenfiscalUsocfdiSat
from domain.entities.catalogs.cat_usocfdi_sat import CatUsocfdiSat


class Cat_usocfdi_filter_tax_regime_repository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def get_usocfdi_filter_tax_regime_repository(self, tax_regime):
        query = (
            select(
                CatUsocfdiSat  
            )
            .select_from(CatRegimenfiscalSat)  
            .join(
                RegimenfiscalUsocfdiSat,
                RegimenfiscalUsocfdiSat.cat_regimenfiscal_sat_id == CatRegimenfiscalSat.cat_regimenfiscal_sat_id
            )
            .join(
                CatUsocfdiSat,
                CatUsocfdiSat.cat_usocfdi_sat_id == RegimenfiscalUsocfdiSat.cat_usocfdi_sat_id
            )
            .where(
                CatRegimenfiscalSat.regimenfiscal_sat == tax_regime
            )
        )

        return self.session_manager.session.exec(query).all()
