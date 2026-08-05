"""
Contact Mining Agent for GetProject.
Extracts owner/founder emails from websites, WHOIS, and email pattern generation.
"""
import logging
import re
from typing import Optional
from urllib.parse import urlparse

from backend.tools.email_scraper import EmailScraper
from backend.tools.whois_lookup import WhoisLookup

logger = logging.getLogger(__name__)

_scraper = EmailScraper()
_whois = WhoisLookup()

GENERIC_PREFIXES = {
    "info", "contact", "hello", "support", "admin", "sales",
    "help", "noreply", "no-reply", "team", "reservations",
    "booking", "enquiries", "enquiry", "mail", "office",
    "service", "feedback", "webmaster", "postmaster",
    "orders", "press", "media", "events", "catering",
}


def contact_mining_agent(state: dict) -> dict:
    """
    LangGraph node: mines contact information from multiple free sources.

    Reads from state:
        - current_business: dict with name, website, phone, address
        - current_audit: dict with has_website, website

    Writes to state:
        - current_contacts: list of contact candidate dicts
    """
    business: dict = state.get("current_business", {})
    audit: dict = state.get("current_audit", {})

    name = business.get("name", "Unknown")
    website = audit.get("website") or business.get("website", "")
    contacts: list[dict] = []

    logger.info(f"📧 Mining contacts for: {name}")

    if not website or not audit.get("has_website", False):
        logger.info("   No website — skipping email scraping")
        return {**state, "current_contacts": contacts}

    # --- Tier 1: Direct website scraping ---
    try:
        scraped = _scraper.scrape(website)
        owner_candidates = scraped.get("owner_candidates", [])
        all_emails = scraped.get("all_emails", [])
        name_hints = scraped.get("owner_name_hints", [])

        for email in owner_candidates:
            contacts.append({
                "email": email,
                "source": "website_scraping",
                "owner_name": name_hints[0] if name_hints else None,
                "is_generic": False,
                "confidence_base": 35,
            })

        # Even generic emails are worth keeping as fallback
        for email in all_emails:
            if email not in [c["email"] for c in contacts]:
                prefix = email.split("@")[0].lower()
                if prefix in GENERIC_PREFIXES:
                    contacts.append({
                        "email": email,
                        "source": "website_generic",
                        "owner_name": None,
                        "is_generic": True,
                        "confidence_base": 15,
                    })

        if owner_candidates:
            logger.info(f"   Found {len(owner_candidates)} owner candidate email(s) on website")
        elif all_emails:
            logger.info(f"   Found {len(all_emails)} generic email(s) on website")
        else:
            logger.info("   No emails found on website")

    except Exception as e:
        logger.warning(f"   Email scraping error: {e}")

    # --- Tier 2: WHOIS lookup ---
    try:
        whois_result = _whois.lookup(website)
        whois_email = whois_result.get("registrant_email")
        whois_name = whois_result.get("registrant_name")

        if whois_email and "@" in whois_email:
            prefix = whois_email.split("@")[0].lower()
            is_generic = prefix in GENERIC_PREFIXES

            # Don't duplicate if already found from scraping
            existing = [c["email"] for c in contacts]
            if whois_email not in existing:
                contacts.append({
                    "email": whois_email,
                    "source": "whois",
                    "owner_name": whois_name,
                    "is_generic": is_generic,
                    "confidence_base": 30 if not is_generic else 15,
                })
                logger.info(f"   WHOIS email: {whois_email}")
    except Exception as e:
        logger.warning(f"   WHOIS lookup error: {e}")

    # --- Tier 3: Email pattern generation from owner name hints ---
    try:
        owner_names = _collect_name_hints(state, contacts)
        domain = _extract_domain(website)

        if owner_names and domain:
            patterns = _generate_patterns(owner_names[0], domain)
            existing_emails = {c["email"] for c in contacts}

            for pattern_email in patterns:
                if pattern_email not in existing_emails:
                    contacts.append({
                        "email": pattern_email,
                        "source": "pattern_generated",
                        "owner_name": owner_names[0],
                        "is_generic": False,
                        "confidence_base": 20,  # Low until SMTP verified
                    })
            if patterns:
                logger.info(f"   Generated {len(patterns)} email pattern(s) for {domain}")
    except Exception as e:
        logger.warning(f"   Pattern generation error: {e}")

    logger.info(f"   Total contacts found: {len(contacts)}")
    return {**state, "current_contacts": contacts}


def _collect_name_hints(state: dict, contacts: list[dict]) -> list[str]:
    """Collect owner name hints from all sources."""
    names: list[str] = []
    for c in contacts:
        n = c.get("owner_name")
        if n and len(n.split()) >= 2:  # Must have at least first + last name
            names.append(n)
    return names


def _extract_domain(url: str) -> Optional[str]:
    """Extract domain from URL."""
    try:
        parsed = urlparse(url if url.startswith("http") else "https://" + url)
        domain = parsed.netloc or parsed.path
        # Remove www.
        return domain.replace("www.", "").strip("/")
    except Exception:
        return None


def _generate_patterns(full_name: str, domain: str) -> list[str]:
    """Generate common email patterns from a full name and domain."""
    parts = full_name.strip().split()
    if len(parts) < 2:
        return []

    f = parts[0].lower()
    l = parts[-1].lower()

    # Remove non-alpha characters
    f = re.sub(r"[^a-z]", "", f)
    l = re.sub(r"[^a-z]", "", l)

    if not f or not l:
        return []

    patterns = [
        f"{f}@{domain}",
        f"{l}@{domain}",
        f"{f}.{l}@{domain}",
        f"{f[0]}{l}@{domain}",
        f"{f}{l[0]}@{domain}",
        f"{f}_{l}@{domain}",
        f"{f[0]}.{l}@{domain}",
    ]

    # Deduplicate
    seen = set()
    unique = []
    for p in patterns:
        if p not in seen:
            seen.add(p)
            unique.append(p)
    return unique
