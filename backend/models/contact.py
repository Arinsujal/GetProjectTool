"""
Contact model — represents discovered and verified contact information for a business owner.
"""
from typing import Optional
from pydantic import BaseModel, Field, field_validator
import re

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")


class ContactInfo(BaseModel):
    """
    Owner/operator contact information with confidence scoring.
    Combines results from website scraping, WHOIS, and SMTP verification.
    """

    # Raw email data
    raw_email: Optional[str] = Field(
        default=None, description="Email address as found in the source"
    )
    owner_name: Optional[str] = Field(
        default=None, description="Owner or contact name found near the email"
    )
    email_domain: Optional[str] = Field(
        default=None, description="Domain extracted from the email address"
    )

    # Classification
    is_generic: bool = Field(
        default=True,
        description=(
            "True if email uses a generic prefix like info@, contact@, "
            "support@, reservations@ etc."
        ),
    )

    # Source tracking
    source: str = Field(
        default="unknown",
        description=(
            "Where this contact was found: 'website_scrape', 'whois', "
            "'generated', 'unknown'"
        ),
    )

    # Confidence & validation
    confidence: float = Field(
        default=0.0,
        description="Confidence score 0-100 that this email reaches the owner",
        ge=0.0,
        le=100.0,
    )
    mx_valid: bool = Field(
        default=False, description="True if the email domain has valid MX records"
    )
    smtp_valid: Optional[bool] = Field(
        default=None,
        description="True if SMTP handshake confirmed deliverability, None if not checked",
    )

    @field_validator("raw_email", mode="before")
    @classmethod
    def normalize_email(cls, v: Optional[str]) -> Optional[str]:
        """Lowercase and strip the email address."""
        if not v:
            return None
        return v.strip().lower()

    @field_validator("email_domain", mode="before")
    @classmethod
    def extract_domain(cls, v: Optional[str], info: any) -> Optional[str]:
        """Auto-extract domain from raw_email if not provided."""
        if v:
            return v.lower().strip()
        return None

    def is_valid_format(self) -> bool:
        """Return True if raw_email passes basic format validation."""
        if not self.raw_email:
            return False
        return bool(EMAIL_REGEX.match(self.raw_email))

    def to_dict(self) -> dict:
        """Return a plain dict representation."""
        return self.model_dump()
