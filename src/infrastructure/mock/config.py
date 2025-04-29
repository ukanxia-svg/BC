from domain.utils.constants import Subsidiaries


BUILD_FLOW_CONFIG = {
    Subsidiaries.NACIONAL: [
        "with_fixed_data",
        "with_details",
        "with_classification",
        "with_addendas"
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
