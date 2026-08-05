"""
Country configuration for GetProject lead generation pipeline.
Defines target countries, excluded countries, cities, and OSM category tags.
"""
import random
from typing import Optional

# ---------------------------------------------------------------------------
# Target countries for lead generation
# ---------------------------------------------------------------------------
TARGET_COUNTRIES: dict[str, str] = {
    "US": "United States",
    "GB": "United Kingdom",
    "AU": "Australia",
    "CA": "Canada",
    "IN": "India",
}

# ---------------------------------------------------------------------------
# Muslim-majority countries to exclude (ISO 3166-1 alpha-2 codes)
# NOTE: India is NOT included — it is a target country
# ---------------------------------------------------------------------------
EXCLUDED_COUNTRIES: set[str] = {
    # Middle East & North Africa
    "SA",  # Saudi Arabia
    "AE",  # United Arab Emirates
    "QA",  # Qatar
    "KW",  # Kuwait
    "BH",  # Bahrain
    "OM",  # Oman
    "YE",  # Yemen
    "IQ",  # Iraq
    "IR",  # Iran
    "JO",  # Jordan
    "SY",  # Syria
    "LB",  # Lebanon
    "EG",  # Egypt
    "LY",  # Libya
    "TN",  # Tunisia
    "DZ",  # Algeria
    "MA",  # Morocco
    "MR",  # Mauritania
    "SD",  # Sudan
    "SO",  # Somalia
    "DJ",  # Djibouti
    "KM",  # Comoros
    # Sub-Saharan Africa
    "SN",  # Senegal
    "GM",  # Gambia
    "GN",  # Guinea
    "GW",  # Guinea-Bissau
    "ML",  # Mali
    "NE",  # Niger
    "TD",  # Chad
    "NG",  # Nigeria (majority Muslim north)
    "BF",  # Burkina Faso
    "SL",  # Sierra Leone
    "CI",  # Côte d'Ivoire
    # Central & South Asia
    "PK",  # Pakistan
    "AF",  # Afghanistan
    "BD",  # Bangladesh
    "MV",  # Maldives
    "TJ",  # Tajikistan
    "TM",  # Turkmenistan
    "UZ",  # Uzbekistan
    "KZ",  # Kazakhstan
    "KG",  # Kyrgyzstan
    "AZ",  # Azerbaijan
    # Southeast Asia
    "MY",  # Malaysia
    "BN",  # Brunei
    "ID",  # Indonesia
    # Other
    "TR",  # Turkey
    "AL",  # Albania
    "BA",  # Bosnia and Herzegovina
    "XK",  # Kosovo
}

# ---------------------------------------------------------------------------
# Cities by country for rotation (8-10 per target country)
# ---------------------------------------------------------------------------
CITIES_BY_COUNTRY: dict[str, list[str]] = {
    "US": [
        "New York",
        "Los Angeles",
        "Chicago",
        "Houston",
        "Phoenix",
        "Philadelphia",
        "San Antonio",
        "San Diego",
        "Dallas",
        "Austin",
        "Seattle",
        "Denver",
        "Portland",
        "Nashville",
        "Atlanta",
    ],
    "GB": [
        "London",
        "Manchester",
        "Birmingham",
        "Leeds",
        "Glasgow",
        "Bristol",
        "Edinburgh",
        "Liverpool",
        "Sheffield",
        "Cardiff",
    ],
    "AU": [
        "Sydney",
        "Melbourne",
        "Brisbane",
        "Perth",
        "Adelaide",
        "Gold Coast",
        "Canberra",
        "Hobart",
        "Darwin",
        "Newcastle",
    ],
    "CA": [
        "Toronto",
        "Vancouver",
        "Montreal",
        "Calgary",
        "Edmonton",
        "Ottawa",
        "Winnipeg",
        "Quebec City",
        "Hamilton",
        "Halifax",
    ],
    "IN": [
        "Mumbai",
        "Delhi",
        "Bangalore",
        "Hyderabad",
        "Ahmedabad",
        "Chennai",
        "Kolkata",
        "Pune",
        "Jaipur",
        "Surat",
        "Lucknow",
        "Kochi",
    ],
}

# ---------------------------------------------------------------------------
# OpenStreetMap amenity tags to search for
# ---------------------------------------------------------------------------
CATEGORY_TAGS: list[str] = [
    "cafe",
    "restaurant",
    "bar",
    "pub",
    "fast_food",
    "coffee_shop",
    "food_court",
    "ice_cream",
    "juice_bar",
]


# ---------------------------------------------------------------------------
# Utility functions
# ---------------------------------------------------------------------------

def is_excluded_country(code: str) -> bool:
    """Return True if the given ISO country code is in the exclusion list."""
    return code.upper() in EXCLUDED_COUNTRIES


def get_random_city(country_code: Optional[str] = None) -> tuple[str, str]:
    """
    Return a (city, country_code) tuple picked at random.

    If country_code is provided, pick a random city from that country.
    Otherwise pick a random country from TARGET_COUNTRIES then a random city.
    """
    if country_code and country_code.upper() in CITIES_BY_COUNTRY:
        code = country_code.upper()
    else:
        code = random.choice(list(TARGET_COUNTRIES.keys()))

    city = random.choice(CITIES_BY_COUNTRY[code])
    return city, code


def get_all_cities() -> list[dict]:
    """
    Return a flat list of all city dicts:
    [{"city": "London", "country_code": "GB", "country_name": "United Kingdom"}, ...]
    """
    result: list[dict] = []
    for code, cities in CITIES_BY_COUNTRY.items():
        country_name = TARGET_COUNTRIES.get(code, code)
        for city in cities:
            result.append(
                {
                    "city": city,
                    "country_code": code,
                    "country_name": country_name,
                }
            )
    return result


def get_cities_for_country(country_code: str) -> list[str]:
    """Return the list of cities for a given country code."""
    return CITIES_BY_COUNTRY.get(country_code.upper(), [])
