"""
Discovery Agent for GetProject.
Finds cafes, restaurants, and bars in a target city using
OpenStreetMap Overpass API (100% free, no API key needed).
"""
import logging
import random
from typing import Optional

from backend.tools.osm_discovery import OSMDiscovery
from backend.tools.country_config import (
    get_random_city,
    TARGET_COUNTRIES,
    EXCLUDED_COUNTRIES,
    CITIES_BY_COUNTRY,
)
from backend.database.db import DatabaseManager
from backend.config import DB_PATH, LEADS_PER_RUN

logger = logging.getLogger(__name__)

_osm = OSMDiscovery()


def discovery_agent(state: dict) -> dict:
    """
    LangGraph node: discovers businesses from OpenStreetMap.

    Reads from state:
        - target_city (str | None)
        - target_country_code (str | None)
        - leads_needed (int)

    Writes to state:
        - candidates: list of business dicts (unseen, filtered)
        - target_city: updated if was None
        - target_country_code: updated if was None
        - target_country_name: human-readable country name
        - errors: appended if discovery fails
    """
    city: Optional[str] = state.get("target_city")
    country_code: Optional[str] = state.get("target_country_code")
    leads_needed: int = state.get("leads_needed", LEADS_PER_RUN)

    # Resolve city/country if not provided
    if not city or not country_code:
        city, country_code = get_random_city(country_code)

    # Safety check — never run on excluded countries
    if country_code.upper() in EXCLUDED_COUNTRIES:
        logger.warning(f"Country {country_code} is excluded. Picking random target.")
        city, country_code = get_random_city()

    country_name = TARGET_COUNTRIES.get(country_code.upper(), country_code)

    logger.info(f"🔍 Discovering businesses in {city}, {country_name}...")

    errors: list[str] = list(state.get("errors", []))
    candidates: list[dict] = []

    try:
        # Fetch 3x what we need to account for filtering + failures
        fetch_limit = leads_needed * 3
        raw_businesses = _osm.search_businesses(city, country_code, limit=fetch_limit)
        logger.info(f"   OSM returned {len(raw_businesses)} raw results for {city}")

        if not raw_businesses:
            # Try a different city in the same country
            backup_cities = [
                c for c in CITIES_BY_COUNTRY.get(country_code.upper(), [])
                if c != city
            ]
            if backup_cities:
                backup_city = random.choice(backup_cities)
                logger.info(f"   Trying backup city: {backup_city}")
                raw_businesses = _osm.search_businesses(backup_city, country_code, limit=fetch_limit)
                city = backup_city

        # Filter out businesses already seen
        with DatabaseManager(DB_PATH) as db:
            for biz in raw_businesses:
                name = biz.get("name", "").strip()
                if not name:
                    continue
                if db.is_business_seen(name, city):
                    logger.debug(f"   Skipping (seen): {name}")
                    continue
                # Enrich with run metadata
                biz["city"] = city
                biz["country_code"] = country_code
                biz["country_name"] = country_name
                candidates.append(biz)

        logger.info(f"   {len(candidates)} new (unseen) candidates after dedup filter")

        if not candidates:
            errors.append(f"No new businesses found in {city}, {country_name}")

    except Exception as e:
        logger.error(f"Discovery agent error: {e}", exc_info=True)
        errors.append(f"Discovery failed for {city}: {str(e)}")

    return {
        **state,
        "target_city": city,
        "target_country_code": country_code,
        "target_country_name": country_name,
        "candidates": candidates,
        "current_candidate_index": 0,
        "errors": errors,
    }
