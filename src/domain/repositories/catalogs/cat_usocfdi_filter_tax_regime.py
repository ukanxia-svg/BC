from sqlmodel import select
from domain.entities.catalogs.cat_regimenfiscal_sat import CatRegimenfiscalSat
from domain.entities.catalogs.cat_regimenfiscal_usocfdi_sat import RegimenfiscalUsocfdiSat
from domain.entities.catalogs.cat_usocfdi_sat import CatUsocfdiSat
from domain.utils.status_enums import Generico


class Cat_usocfdi_filter_tax_regime_repository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def get_usocfdi_filter_tax_regime_repository(self, tax_regime_id):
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
                CatRegimenfiscalSat.cat_regimenfiscal_sat_id == tax_regime_id
            )
            .where(
                CatRegimenfiscalSat.object_status_id == Generico.ACTIVO.value
            )
        )

        return self.session_manager.session.exec(query).all()
    
    def get_usocfdi_data_by_usocfdi(self, usocfdi):
        return self.session_manager.session.query(CatUsocfdiSat).filter(CatUsocfdiSat.usocfdi_sat == usocfdi).first()
