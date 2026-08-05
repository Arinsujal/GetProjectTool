"""
Website audit model — represents the full technical audit of a business website.
"""
from typing import Optional
from pydantic import BaseModel, Field


class WebsiteAudit(BaseModel):
    """
    Full website audit result combining PageSpeed, tech stack detection,
    design scoring, and on-page SEO checks.
    """

    # Identity
    business_name: str = Field(..., description="Name of the audited business")
    website: Optional[str] = Field(default=None, description="Audited URL")
    has_website: bool = Field(
        default=False, description="True if the business has any website at all"
    )

    # PageSpeed / Core Web Vitals scores (0–100 Google scale)
    performance_score: Optional[float] = Field(
        default=None, description="PageSpeed performance score 0-100", ge=0, le=100
    )
    seo_score: Optional[float] = Field(
        default=None, description="PageSpeed SEO score 0-100", ge=0, le=100
    )
    accessibility_score: Optional[float] = Field(
        default=None, description="PageSpeed accessibility score 0-100", ge=0, le=100
    )
    best_practices_score: Optional[float] = Field(
        default=None, description="PageSpeed best-practices score 0-100", ge=0, le=100
    )

    # Core Web Vitals (seconds)
    page_load_seconds: Optional[float] = Field(
        default=None, description="Estimated page load time in seconds"
    )
    fcp_seconds: Optional[float] = Field(
        default=None, description="First Contentful Paint in seconds"
    )
    lcp_seconds: Optional[float] = Field(
        default=None, description="Largest Contentful Paint in seconds"
    )
    cls_score: Optional[float] = Field(
        default=None, description="Cumulative Layout Shift score"
    )

    # Technical flags
    has_ssl: bool = Field(
        default=False, description="True if site uses HTTPS with valid SSL"
    )
    cms_detected: Optional[str] = Field(
        default=None, description="CMS name if detected: WordPress, Wix, Squarespace, etc."
    )
    tech_stack: list[str] = Field(
        default_factory=list,
        description="List of detected technologies: jQuery, Bootstrap, React, etc.",
    )

    # Mobile & UX
    is_mobile_friendly: Optional[bool] = Field(
        default=None, description="True if site passes mobile-friendly check"
    )

    # On-page SEO checks
    meta_description_present: bool = Field(
        default=False, description="True if <meta name='description'> is present"
    )
    h1_present: bool = Field(
        default=False, description="True if an <h1> tag is present"
    )
    has_contact_page: bool = Field(
        default=False, description="True if a contact page was found"
    )
    has_about_page: bool = Field(
        default=False, description="True if an about/our-story page was found"
    )

    # Design scoring (Gemini Vision)
    design_score: Optional[float] = Field(
        default=None,
        description="Design quality score 1-10 from Gemini Vision analysis",
        ge=1,
        le=10,
    )
    design_issues: list[str] = Field(
        default_factory=list, description="Specific design problems identified"
    )
    design_strengths: list[str] = Field(
        default_factory=list, description="Positive design aspects identified"
    )
    design_era: Optional[str] = Field(
        default=None,
        description="Estimated design era: '2010s', '2015-era', 'modern', etc.",
    )

    # Calculated opportunity score
    opportunity_score: float = Field(
        default=0.0,
        description="Overall freelance opportunity score 0-100 (higher = better lead)",
        ge=0,
        le=100,
    )

    def to_dict(self) -> dict:
        """Return a plain dict representation."""
        return self.model_dump()
