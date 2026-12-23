# Structured Philippine PSGC-style address hierarchy for mobile checkout dropdowns
PH_LOCATIONS = [
    {
        "region": "NCR - National Capital Region",
        "provinces": [
            {
                "province": "Metro Manila",
                "cities": [
                    {
                        "city": "Mandaluyong City",
                        "postal_code": "1550",
                        "sameday_eligible": True,
                        "barangays": ["Mauway", "Highway Hills", "Wack-Wack Greenhills", "Plainview"],
                    },
                    {
                        "city": "Makati City",
                        "postal_code": "1200",
                        "sameday_eligible": True,
                        "barangays": ["Bel-Air", "Poblacion", "San Lorenzo", "Legazpi Village"],
                    },
                    {
                        "city": "Quezon City",
                        "postal_code": "1100",
                        "sameday_eligible": True,
                        "barangays": ["Diliman", "Kamuning", "Cubao", "Katipunan"],
                    },
                ],
            }
        ],
    },
    {
        "region": "Region IV-A (CALABARZON)",
        "provinces": [
            {
                "province": "Laguna",
                "cities": [
                    {
                        "city": "Biñan City",
                        "postal_code": "4024",
                        "sameday_eligible": True,
                        "barangays": ["Canlalay", "Platero", "San Antonio", "Sto. Tomas"],
                    },
                    {
                        "city": "Santa Rosa City",
                        "postal_code": "4026",
                        "sameday_eligible": True,
                        "barangays": ["Balibago", "Don Jose", "Tagapo", "Pulong Santa Cruz"],
                    },
                ],
            },
            {
                "province": "Cavite",
                "cities": [
                    {
                        "city": "Dasmariñas City",
                        "postal_code": "4114",
                        "sameday_eligible": True,
                        "barangays": ["Burol", "Salitran", "Paliparan", "Sampaloc"],
                    }
                ],
            },
        ],
    },
    {
        "region": "Region VII (Central Visayas)",
        "provinces": [
            {
                "province": "Cebu",
                "cities": [
                    {
                        "city": "Cebu City",
                        "postal_code": "6000",
                        "sameday_eligible": False,
                        "barangays": ["Lahug", "Banilad", "Mabolo", "Guadalupe"],
                    }
                ],
            }
        ],
    },
]