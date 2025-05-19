from domain.utils.constants import Subsidiaries


BUILD_FLOW_CONFIG = {
    Subsidiaries.NACIONAL.value: [
        "with_fixed_data",
        "with_details",
        "with_classification",
        "with_contracts",
        "with_addendas",
        "with_electronic_postmark",
		"with_xml",
    ],
	"DEFAULT": [
		"with_fixed_data",
		"with_details",
		"with_totals"
	],
    "GUATEMALA": [
        "with_fixed_data",
        "with_details",
        "with_totals"
    ],
    "HONDURAS": [
        "with_fixed_data",
        "with_details",
        "with_addendas"
    ]
}
