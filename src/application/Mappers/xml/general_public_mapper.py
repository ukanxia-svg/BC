

from domain.entities2.Invoices.GeneralPublicEntity import GeneralPublic
from domain.entities2.Invoices.XmlEntity import GeneralPublicData


def map_to_general_public_xml(data: dict) -> GeneralPublicData:
	"""
	Maps the general public data to XML format.
	"""
	general_public = GeneralPublicData(
		meses=data.get("meses_value", ""),
		perioricidad=data.get("perioricidad_value", ""),
		year=data.get("year", ""),
	)
	
	return general_public