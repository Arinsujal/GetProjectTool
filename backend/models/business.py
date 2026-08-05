"""
Business discovery model — represents a raw business found via OSM or other sources.
"""
from typing import Optional
from pydantic import BaseModel, Field, field_validator


class Business(BaseModel):
    """
    A raw business candidate discovered during the discovery phase.
    Fields are intentionally broad to accommodate varied OSM data quality.
    """

    name: str = Field(..., description="Business name as found in OSM/source")
    country_code: str = Field(..., description="ISO-2 country code, e.g. 'US'")
    city: str = Field(..., description="City where the business is located")
    category: str = Field(
        default="restaurant",
        description="OSM amenity tag: restaurant, cafe, bar, pub, fast_food, etc.",
    )
    website: Optional[str] = Field(
        default=None, description="Business website URL if available"
    )
    phone: Optional[str] = Field(
        default=None, description="Phone number as found in OSM"
    )
    address: Optional[str] = Field(
        default=None, description="Street address as found in OSM"
    )
    latitude: Optional[float] = Field(
        default=None, description="Latitude coordinate", ge=-90.0, le=90.0
    )
    longitude: Optional[float] = Field(
        default=None, description="Longitude coordinate", ge=-180.0, le=180.0
    )
    source: str = Field(
        default="osm", description="Data source: 'osm', 'google', 'manual'"
    )
    osm_id: Optional[str] = Field(
        default=None, description="OpenStreetMap node/way/relation ID"
    )

    @field_validator("website", mode="before")
    @classmethod
    def clean_website(cls, v: Optional[str]) -> Optional[str]:
        """Normalize website URL — ensure it starts with http."""
        if not v:
            return None
        v = v.strip()
        if not v:
            return None
        if not v.startswith(("http://", "https://")):
            v = "https://" + v
        return v

    @field_validator("country_code", mode="before")
    @classmethod
    def upper_country_code(cls, v: str) -> str:
        return v.upper() if v else v

    @field_validator("name", mode="before")
    @classmethod
    def clean_name(cls, v: str) -> str:
        return v.strip() if v else v

    def to_dict(self) -> dict:
        """Return a plain dict representation."""
        return self.model_dump()
