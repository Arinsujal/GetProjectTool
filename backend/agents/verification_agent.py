"""
Verification agent — validates email candidates and assigns confidence scores.
Uses domain matching, MX records, and SMTP handshake checks.
"""
import logging
from typing import Optional
from urllib.parse import urlparse

from backend.tools.dns_checker import DNSChecker
from backend.tools.smtp_verifier import SMTPVerifier

logger = logging.getLogger(__name__)

# -----------------------------------------------------------------------
# Confidence scoring weights
# -----------------------------------------------------------------------
CONFIDENCE_BASE: float = 30.0          # Found somewhere
CONFIDENCE_DOMAIN_MATCH: float = 25.0  # Email domain matches website domain
CONFIDENCE_MX_VALID: float = 20.0      # MX records exist for email domain
CONFIDENCE_SMTP_VALID: float = 20.0    # SMTP handshake confirmed deliverable
CONFIDENCE_PERSONAL_PATTERN: float = 5.0  # Looks like a personal email (firstname@)

# Maximum confidence cap
CONFIDENCE_MAX: float = 100.0

# Sources and their reliability ordering
SOURCE_PRIORITY = {
    "whois": 4,
    "website_scrape": 3,
    "generated": 2,
    "website_scrape_generic": 1,
    "unknown": 0,
}


def _looks_personal(email: str) -> bool:
    """
    Heuristic: return True if the email looks like a personal address
    (e.g. john@, sarah.jones@, mike_smith@).
    """
    if not email or "@" not in email:
        return False
    prefix = email.split("@")[0].lower()
    # Personal emails tend to be short (2-20 chars) and not all-lowercase-words
    if not (2 <= len(prefix) <= 25):
        return False
    # Contains a dot or underscore between name parts
    has_separator = "." in prefix or "_" in prefix
    # Does not start with obvious generic terms
    generic_starts = {
        "info", "contact", "hello", "support", "admin", "sales",
        "help", "team", "mail", "office", "service", "feedback",
    }
    starts_generic = any(prefix.startswith(g) for g in generic_starts)
    return not starts_generic


def _extract_website_domain(website: Optional[str]) -> str:
    """Extract domain from a website URL."""
    if not website:
        return ""
    try:
        if not website.startswith(("http://", "https://")):
            website = "https://" + website
        parsed = urlparse(website)
        domain = parsed.netloc.lower()
        if domain.startswith("www."):
            domain = domain[4:]
        return domain.split(":")[0]
    except Exception:
        return ""


def _calculate_confidence(
    candidate: dict,
    website_domain: str,
    mx_valid: bool,
    smtp_result: dict,
) -> float:
    """
    Calculate confidence score for a single email candidate.

    Args:
        candidate: Contact candidate dict from contact_mining_agent.
        website_domain: Domain extracted from the business website.
        mx_valid: Whether the email domain has MX records.
        smtp_result: Result dict from SMTPVerifier.verify().

    Returns:
        Confidence score (0-100).
    """
    score = CONFIDENCE_BASE

    # Domain match bonus
    if candidate.get("domain_match") or (
        website_domain and "@" in candidate.get("email", "") and
        candidate["email"].split("@")[-1].lower() == website_domain
    ):
        score += CONFIDENCE_DOMAIN_MATCH

    # MX record bonus
    if mx_valid:
        score += CONFIDENCE_MX_VALID

    # SMTP confirmation bonus
    smtp_status = smtp_result.get("status", "error")
    if smtp_status == "valid":
        score += CONFIDENCE_SMTP_VALID
    elif smtp_status == "invalid":
        # Hard negative signal — this email does not exist
        score = max(0.0, score - 40.0)
    elif smtp_status in ("catch_all", "timeout", "error"):
        # Ambiguous — no penalty, no bonus
        pass

    # Personal-looking pattern bonus
    if _looks_personal(candidate.get("email", "")):
        score += CONFIDENCE_PERSONAL_PATTERN

    # Penalty for generic email (lower priority)
    if candidate.get("is_generic", False):
        score = max(0.0, score - 15.0)

    # Penalty for generated (unverified pattern)
    if candidate.get("source") == "generated" and smtp_status not in ("valid",):
        score = max(0.0, score - 10.0)

    return min(CONFIDENCE_MAX, round(score, 1))


def verification_agent(state: dict) -> dict:
    """
    Verify email candidates and select the best one.

    Reads from state:
        - ``current_contacts`` (list[dict]): Candidates from contact_mining_agent.
        - ``current_business`` (dict): Current business being processed.
        - ``current_audit`` (dict): Audit result with website URL.

    Writes to state:
        - ``verified_email`` (str|None): Best verified email address.
        - ``verified_email_confidence`` (float): Confidence score 0-100.
        - ``verified_owner_name`` (str|None): Owner name if found.
        - ``email_source`` (str): Source of the selected email.
        - ``mx_valid`` (bool): Whether the email domain has MX records.
        - ``smtp_valid`` (bool|None): SMTP handshake result.
    """
    contacts: list[dict] = state.get("current_contacts", [])
    business: Optional[dict] = state.get("current_business", {})
    audit: Optional[dict] = state.get("current_audit", {})

    business_name = (business or {}).get("name", "Unknown")
    website = (business or {}).get("website") or (audit or {}).get("website")
    website_domain = _extract_website_domain(website)

    logger.info(
        "Verification agent: %d candidates for %s (domain=%s)",
        len(contacts),
        business_name,
        website_domain,
    )

    # Default outputs
    default_output = {
        **state,
        "verified_email": None,
        "verified_email_confidence": 0.0,
        "verified_owner_name": None,
        "email_source": "none",
        "mx_valid": False,
        "smtp_valid": None,
    }

    if not contacts:
        logger.debug("No contact candidates for %s", business_name)
        return default_output

    dns_checker = DNSChecker()
    smtp_verifier = SMTPVerifier()

    # Sort candidates by source priority (most reliable first)
    sorted_candidates = sorted(
        contacts,
        key=lambda c: (
            SOURCE_PRIORITY.get(c.get("source", "unknown"), 0),
            -int(c.get("is_generic", True)),  # non-generic preferred
            int(c.get("domain_match", False)),  # domain match preferred
        ),
        reverse=True,
    )

    scored_candidates: list[dict] = []

    for candidate in sorted_candidates:
        email = candidate.get("email", "")
        if not email or "@" not in email:
            continue

        email_domain = email.split("@")[-1].lower()

        # MX check (skip for generated patterns we haven't verified yet)
        mx_valid = False
        try:
            mx_valid = dns_checker.check_mx(email_domain)
        except Exception as exc:
            logger.debug("MX check failed for %s: %s", email_domain, exc)

        # SMTP check (only for non-generated, or if MX is valid)
        smtp_result: dict = {"status": "error", "valid": False, "response_code": None}
        if mx_valid or candidate.get("source") in ("whois", "website_scrape"):
            try:
                smtp_result = smtp_verifier.verify(email)
                logger.debug(
                    "SMTP check for %s: status=%s code=%s",
                    email,
                    smtp_result.get("status"),
                    smtp_result.get("response_code"),
                )
            except Exception as exc:
                logger.debug("SMTP verification failed for %s: %s", email, exc)

        confidence = _calculate_confidence(candidate, website_domain, mx_valid, smtp_result)

        scored_candidates.append(
            {
                "email": email,
                "confidence": confidence,
                "source": candidate.get("source", "unknown"),
                "owner_name": candidate.get("owner_name"),
                "is_generic": candidate.get("is_generic", True),
                "mx_valid": mx_valid,
                "smtp_status": smtp_result.get("status", "error"),
                "smtp_valid": smtp_result.get("valid", False),
            }
        )

        # Early exit if we found a highly confident email
        if confidence >= 75 and smtp_result.get("status") == "valid":
            logger.info(
                "High-confidence email found for %s: %s (%.0f%%)",
                business_name,
                email,
                confidence,
            )
            break

    if not scored_candidates:
        return default_output

    # Pick the best candidate
    best = max(scored_candidates, key=lambda c: c["confidence"])

    logger.info(
        "Best email for %s: %s (confidence=%.1f, source=%s, mx=%s, smtp=%s)",
        business_name,
        best["email"],
        best["confidence"],
        best["source"],
        best["mx_valid"],
        best["smtp_status"],
    )

    return {
        **state,
        "verified_email": best["email"],
        "verified_email_confidence": best["confidence"],
        "verified_owner_name": best.get("owner_name"),
        "email_source": best["source"],
        "mx_valid": best["mx_valid"],
        "smtp_valid": best.get("smtp_valid"),
    }
