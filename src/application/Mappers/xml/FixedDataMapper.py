

from domain.entities2.Invoices.InvoiceFixedDataEntity import InvoiceFixData
from domain.entities2.Invoices.XmlEntity import FixedData
from domain.utils.replace_to_str import replace_none


def map_to_fixed_data_xml(fixed_data: InvoiceFixData) -> FixedData:
	return FixedData(
			estado=fixed_data.state,
			colonia=fixed_data.locality,
			codigo_postal=replace_none(fixed_data.cp),
			calle=fixed_data.street,
			localidad=fixed_data.locality,
			municipio=fixed_data.borough,
			numero_interior=replace_none(fixed_data.indoor_number, ""),
			numero_exterior=replace_none(fixed_data.outdoor_number, ""),
			pais=replace_none(fixed_data.country_sat_key, fixed_data.country),
			regimen_fiscal=fixed_data.regimen_fiscal_value,
			usocfdi_sat=fixed_data.usocfdi_sat,
			name=replace_none(fixed_data.name, ""),
			rfc=replace_none(fixed_data.rfc, ""),
			short_name=replace_none(fixed_data.short_name, ""),
		)