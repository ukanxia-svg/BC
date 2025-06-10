from domain.utils.constants import Features, Subsidiaries


BUILD_FLOW_CONFIG = {
    Subsidiaries.NACIONAL.value: [
        "with_fixed_data",
        "with_details",
        "with_amount_retained",
        "with_general_public",
        "with_classification",
        "with_contracts",
        "with_cfdi_relationship",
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

DEFAULT_FEATURES = [
    {"name": Features.FEATURE_FLAG_KEY.value, "enabled": False},
]