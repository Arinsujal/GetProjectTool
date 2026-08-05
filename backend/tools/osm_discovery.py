"""
OSM Discovery tool — finds cafes, restaurants, bars using the Overpass API.
Uses the `overpy` library for clean Overpass QL queries.
"""
import logging
import time
from typing import Optional

import overpy

from backend.tools.country_config import CATEGORY_TAGS

logger = logging.getLogger(__name__)

# Overpass API endpoints (rotate if primary is slow)
OVERPASS_ENDPOINTS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
]

# Overpass QL template — searches within a named city area
OVERPASS_QUERY_TEMPLATE = """
[out:json][timeout:60];
area[name="{city}"][admin_level~"^[2-8]$"]->.searchArea;
(
  node["amenity"="restaurant"](area.searchArea);
  node["amenity"="cafe"](area.searchArea);
  node["amenity"="bar"](area.searchArea);
  node["amenity"="pub"](area.searchArea);
  node["amenity"="fast_food"](area.searchArea);
  node["amenity"="coffee_shop"](area.searchArea);
  node["amenity"="food_court"](area.searchArea);
  node["amenity"="ice_cream"](area.searchArea);
  node["amenity"="juice_bar"](area.searchArea);
);
out body;
"""

# Fallback query without admin_level filter (broader match)
OVERPASS_QUERY_FALLBACK = """
[out:json][timeout:60];
area[name="{city}"]->.searchArea;
(
  node["amenity"="restaurant"](area.searchArea);
  node["amenity"="cafe"](area.searchArea);
  node["amenity"="bar"](area.searchArea);
  node["amenity"="pub"](area.searchArea);
  node["amenity"="fast_food"](area.searchArea);
);
out body;
"""


class OSMDiscovery:
    """
    Discovers food & beverage businesses from OpenStreetMap via Overpass API.
    Returns normalised business dicts ready for the discovery agent.
    """

    def __init__(self) -> None:
        self.api = overpy.Overpass()

    def _make_query(self, city: str, use_fallback: bool = False) -> str:
        """Return the formatted Overpass QL query string."""
        template = OVERPASS_QUERY_FALLBACK if use_fallback else OVERPASS_QUERY_TEMPLATE
        return template.format(city=city.replace('"', ""))

    def _normalise_node(self, node: overpy.Node, country_code: str) -> Optional[dict]:
        """
        Convert an Overpass node into a normalised business dict.
        Returns None if the node has no name (unusable).
        """
        tags = node.tags or {}
        name = tags.get("name", "").strip()
        if not name:
            return None

        # Build address string from parts
        house_number = tags.get("addr:housenumber", "")
        street = tags.get("addr:street", "")
        address_parts = [p for p in [house_number, street] if p]
        address = " ".join(address_parts) if address_parts else None

        # Normalise website URL
        website = tags.get("website") or tags.get("contact:website")
        if website:
            website = website.strip()
            if not website.startswith(("http://", "https://")):
                website = "https://" + website

        return {
            "name": name,
            "country_code": country_code,
            "city": "",  # will be filled in by caller
            "category": tags.get("amenity", "restaurant"),
            "website": website,
            "phone": tags.get("phone") or tags.get("contact:phone"),
            "address": address,
            "latitude": float(node.lat) if node.lat is not None else None,
            "longitude": float(node.lon) if node.lon is not None else None,
            "source": "osm",
            "osm_id": str(node.id),
        }

    def search_businesses(
        self, city: str, country_code: str, limit: int = 100
    ) -> list[dict]:
        """
        Search for cafes, restaurants, and bars in a city using Overpass QL.

        Args:
            city: City name to search within.
            country_code: ISO-2 country code of the city.
            limit: Maximum number of results to return.

        Returns:
            List of normalised business dicts.  Businesses without a name
            are silently filtered out.  Many will not have websites — that
            is intentional (no-website = high-opportunity lead).
        """
        results: list[dict] = []

        for use_fallback in (False, True):
            query = self._make_query(city, use_fallback=use_fallback)
            try:
                logger.info(
                    "Querying Overpass for city=%s country=%s (fallback=%s)",
                    city,
                    country_code,
                    use_fallback,
                )
                
                # Direct HTTP request with custom headers to prevent 406 errors
                import requests
                endpoint = OVERPASS_ENDPOINTS[0]
                headers = {
                    "User-Agent": "GetProjectLeadGen/1.0 (contact@getproject.local)",
                    "Accept": "*/*",
                }
                
                logger.debug("Sending GET request to Overpass endpoint: %s", endpoint)
                resp = requests.get(
                    endpoint,
                    params={"data": query},
                    headers=headers,
                    timeout=60
                )
                
                # Handle fallback if primary endpoint returns 406 or rate limits
                if resp.status_code in (406, 429) or resp.status_code >= 500:
                    endpoint = OVERPASS_ENDPOINTS[1]
                    logger.warning("Endpoint returned status %d. Trying backup: %s", resp.status_code, endpoint)
                    resp = requests.get(
                        endpoint,
                        params={"data": query},
                        headers=headers,
                        timeout=60
                    )
                
                resp.raise_for_status()
                
                # Parse response string using overpy parser
                response = self.api.parse_json(resp.text)
                nodes = response.nodes

                if not nodes and not use_fallback:
                    logger.warning(
                        "No nodes found for %s with admin_level filter, trying fallback…",
                        city,
                    )
                    continue  # try the fallback query

                for node in nodes:
                    normalised = self._normalise_node(node, country_code)
                    if normalised:
                        normalised["city"] = city
                        results.append(normalised)
                        if len(results) >= limit:
                            break

                logger.info(
                    "Overpass returned %d named businesses for %s",
                    len(results),
                    city,
                )
                break  # success — no need to try fallback

            except overpy.exception.OverPyException as exc:
                logger.warning("Overpass API error for %s: %s", city, exc)
                if not use_fallback:
                    time.sleep(2)
                    continue
            except Exception as exc:  # noqa: BLE001
                logger.error("Unexpected error in Overpass query for %s: %s", city, exc)
                if not use_fallback:
                    time.sleep(2)
                    continue

        return results[:limit]

    def search_multiple_cities(
        self, cities: list[str], country_code: str, per_city_limit: int = 60
    ) -> list[dict]:
        """
        Search multiple cities and aggregate results.

        Args:
            cities: List of city names.
            country_code: ISO-2 country code shared by all cities.
            per_city_limit: Max businesses per city query.

        Returns:
            Combined deduplicated list (by osm_id).
        """
        seen_ids: set[str] = set()
        all_results: list[dict] = []

        for city in cities:
            try:
                businesses = self.search_businesses(city, country_code, limit=per_city_limit)
                for biz in businesses:
                    osm_id = biz.get("osm_id", "")
                    if osm_id and osm_id in seen_ids:
                        continue
                    if osm_id:
                        seen_ids.add(osm_id)
                    all_results.append(biz)
                # Polite delay between city queries
                time.sleep(1)
            except Exception as exc:  # noqa: BLE001
                logger.error("Failed to search city %s: %s", city, exc)
                continue

        return all_results
