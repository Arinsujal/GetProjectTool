"""
Lead model — the final assembled output combining Business + Audit + Contact data.
"""
import uuid
from datetime import datetime, timezone
from typing import Optional
from pydantic import BaseModel, Field, field_validator


def _new_uuid() -> str:
    return str(uuid.uuid4())


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Lead(BaseModel):
    """
    Complete lead record exported to the CSV and stored in the database.
    Combines all data gathered across the discovery, audit, contact-mining,
    and verification pipeline stages.
    """

    # Identity
    id: str = Field(default_factory=_new_uuid, description="Unique UUID for this lead")

    # Business info (from Business model)
    business_name: str = Field(..., description="Business name")
    country: str = Field(default="", description="Full country name, e.g. 'United States'")
    country_code: str = Field(default="", description="ISO-2 country code, e.g. 'US'")
    city: str = Field(default="", description="City name")
    category: str = Field(default="", description="Business category / amenity type")

    # Website
    website: Optional[str] = Field(default=None, description="Business website URL")
    has_website: bool = Field(default=False, description="True if a website was found")

    # Audit scores
    opportunity_score: float = Field(
        default=0.0, description="Opportunity score 0-100", ge=0.0, le=100.0
    )
    performance_score: Optional[float] = Field(
        default=None, description="PageSpeed performance 0-100"
    )
    design_score: Optional[float] = Field(
        default=None, description="Design quality 1-10"
    )
    seo_score: Optional[float] = Field(
        default=None, description="PageSpeed SEO score 0-100"
    )
    accessibility_score: Optional[float] = Field(
        default=None, description="PageSpeed accessibility score 0-100"
    )
    best_practices_score: Optional[float] = Field(
        default=None, description="PageSpeed best practices score 0-100"
    )

    # Technical flags
    has_ssl: bool = Field(default=False, description="True if HTTPS/SSL is valid")
    cms_detected: Optional[str] = Field(default=None, description="Detected CMS name")
    tech_stack: list[str] = Field(
        default_factory=list, description="Detected technologies"
    )

    # Core Web Vitals
    page_load_seconds: Optional[float] = Field(
        default=None, description="Estimated page load seconds"
    )
    fcp_seconds: Optional[float] = Field(default=None, description="First Contentful Paint")
    lcp_seconds: Optional[float] = Field(default=None, description="Largest Contentful Paint")
    cls_score: Optional[float] = Field(
        default=None, description="Cumulative Layout Shift score"
    )
    is_mobile_friendly: Optional[bool] = Field(default=None)

    # SEO flags
    meta_description_present: bool = Field(default=False)
    h1_present: bool = Field(default=False)
    has_contact_page: bool = Field(default=False)
    has_about_page: bool = Field(default=False)

    # Design audit
    design_issues: list[str] = Field(default_factory=list)
    design_strengths: list[str] = Field(default_factory=list)
    design_era: Optional[str] = Field(default=None)

    # Issues list (for CSV export)
    main_issues: list[str] = Field(
        default_factory=list, description="Human-readable list of top issues found"
    )

    # Contact
    owner_name: Optional[str] = Field(default=None, description="Owner or contact name")
    owner_email: Optional[str] = Field(default=None, description="Best email found")
    email_confidence: float = Field(
        default=0.0, description="Email confidence score 0-100", ge=0.0, le=100.0
    )
    email_source: Optional[str] = Field(
        default=None, description="Source of the email: website_scrape, whois, generated"
    )
    mx_valid: bool = Field(
        default=False, description="True if email domain has MX records"
    )
    smtp_valid: Optional[bool] = Field(
        default=None, description="SMTP handshake result"
    )

    # Business location
    phone: Optional[str] = Field(default=None)
    address: Optional[str] = Field(default=None)
    latitude: Optional[float] = Field(default=None)
    longitude: Optional[float] = Field(default=None)
    osm_id: Optional[str] = Field(default=None, description="OpenStreetMap node ID")

    # AI-generated pitch
    pitch_angle: str = Field(
        default="", description="Personalized pitch angle for outreach"
    )

    # Run metadata
    run_id: str = Field(..., description="UUID of the pipeline run that produced this lead")
    run_date: datetime = Field(
        default_factory=_utcnow, description="UTC timestamp when this lead was generated"
    )
    exported_at: Optional[datetime] = Field(
        default=None, description="UTC timestamp when exported to CSV"
    )

    @field_validator("country_code", mode="before")
    @classmethod
    def upper_country(cls, v: str) -> str:
        return v.upper() if v else v

    @field_validator("owner_email", mode="before")
    @classmethod
    def lower_email(cls, v: Optional[str]) -> Optional[str]:
        return v.strip().lower() if v else None

    def to_csv_row(self) -> dict:
        """
        Return a flat dict suitable for CSV export with columns in the
        canonical order required by the spec.
        """
        return {
            "lead_id": self.id,
            "business_name": self.business_name,
            "country": self.country,
            "city": self.city,
            "category": self.category,
            "website": self.website or "",
            "has_website": str(self.has_website),
            "opportunity_score": round(self.opportunity_score, 1),
            "performance_score": (
                round(self.performance_score, 1) if self.performance_score is not None else ""
            ),
            "design_score": (
                round(self.design_score, 1) if self.design_score is not None else ""
            ),
            "seo_score": (
                round(self.seo_score, 1) if self.seo_score is not None else ""
            ),
            "has_ssl": str(self.has_ssl),
            "cms_detected": self.cms_detected or "",
            "main_issues": " | ".join(self.main_issues),
            "owner_name": self.owner_name or "",
            "owner_email": self.owner_email or "",
            "email_confidence": round(self.email_confidence, 1),
            "phone": self.phone or "",
            "address": self.address or "",
            "pitch_angle": self.pitch_angle,
            "run_date": self.run_date.isoformat() if self.run_date else "",
        }

    def to_dict(self) -> dict:
        """Return a JSON-serialisable dict (dates as ISO strings)."""
        data = self.model_dump()
        data["run_date"] = self.run_date.isoformat() if self.run_date else None
        data["exported_at"] = self.exported_at.isoformat() if self.exported_at else None
        return data
