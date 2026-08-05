"""
WHOIS lookup tool — extracts registrant contact info from domain WHOIS records.
Filters out privacy proxy emails automatically.
"""
import logging
from typing import Optional
from urllib.parse import urlparse

logger = logging.getLogger(__name__)

# Attempt to import python-whois — graceful degradation
try:
    import whois as python_whois

    WHOIS_AVAILABLE = True
    logger.debug("python-whois is available.")
except ImportError:
    WHOIS_AVAILABLE = False
    logger.warning("python-whois not installed. WHOIS lookups will be disabled.")

# Privacy proxy service domains — registrant emails from these domains
# belong to anonymisation services, NOT the actual business owner
PRIVACY_PROXY_DOMAINS: set[str] = {
    "whoisguard.com",
    "domainsbyproxy.com",
    "privacy.domains",
    "whoisprivacyprotect.com",
    "privacyprotect.org",
    "networksolutionsprivateregistration.com",
    "withheldforprivacy.com",
    "contactprivacy.com",
    "registrar-servers.com",
    "privateregistration.com",
    "privacyguardian.org",
    "anonymize.com",
    "anonymize.it",
    "domains-anonymizer.com",
    "identity-protect.org",
    "privacypost.ch",
    "domainprivacygroup.com",
    "registrantsprotect.com",
    "gkg.net",
    "perfora.net",
    "namecheap.com",  # Namecheap privacy shield emails
    "1und1.com",
    "ionos.com",
    "tucows.com",
    "enom.com",
}


def _is_privacy_proxy(email: str) -> bool:
    """Return True if the email belongs to a known privacy proxy service."""
    if not email or "@" not in email:
        return True
    domain = email.split("@")[-1].lower().strip()
    return any(proxy in domain for proxy in PRIVACY_PROXY_DOMAINS)


def _extract_domain(url: str) -> Optional[str]:
    """Extract the registrable domain from a full URL."""
    if not url:
        return None
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    try:
        parsed = urlparse(url)
        domain = parsed.netloc.lower()
        # Remove www. prefix
        if domain.startswith("www."):
            domain = domain[4:]
        return domain if domain else None
    except Exception:
        return None


def _pick_best_email(emails) -> Optional[str]:
    """
    From a list or string of registrant emails, pick the best non-proxy one.

    WHOIS sometimes returns a list, sometimes a string.
    """
    if not emails:
        return None

    if isinstance(emails, str):
        email_list = [emails]
    elif isinstance(emails, list):
        email_list = emails
    else:
        email_list = [str(emails)]

    for email in email_list:
        email = email.strip().lower()
        if email and "@" in email and not _is_privacy_proxy(email):
            return email

    return None


def _pick_best_name(names) -> Optional[str]:
    """Pick the best registrant name from a list or string."""
    if not names:
        return None
    if isinstance(names, str):
        name = names.strip()
    elif isinstance(names, list):
        name = names[0].strip() if names else ""
    else:
        name = str(names).strip()

    # Filter out obviously placeholder/corporate names
    junk_names = {
        "redacted for privacy",
        "data redacted",
        "not disclosed",
        "privacy service",
        "private",
        "withheld",
        "n/a",
        "na",
        "",
    }
    if name.lower() in junk_names:
        return None
    return name if name else None


class WhoisLookup:
    """
    Retrieves WHOIS registration information for a domain.
    Filters out privacy proxy emails and returns registrant contact details.
    """

    def lookup(self, url: str) -> dict:
        """
        Perform a WHOIS lookup for the domain in the given URL.

        Args:
            url: Full URL or domain to look up.

        Returns:
            Dict with:
            - ``registrant_email`` (str|None): Real registrant email if found.
            - ``registrant_name`` (str|None): Registrant name if found.
            - ``registrar`` (str|None): Domain registrar name.
            - ``is_privacy_protected`` (bool): True if privacy proxy detected.
            - ``error`` (str|None): Error message if lookup failed.
        """
        empty_result = {
            "registrant_email": None,
            "registrant_name": None,
            "registrar": None,
            "is_privacy_protected": False,
            "error": None,
        }

        if not WHOIS_AVAILABLE:
            empty_result["error"] = "whois_not_installed"
            return empty_result

        domain = _extract_domain(url)
        if not domain:
            empty_result["error"] = "invalid_url"
            return empty_result

        try:
            logger.debug("WHOIS lookup for domain: %s", domain)
            w = python_whois.whois(domain)

            if not w:
                empty_result["error"] = "no_whois_data"
                return empty_result

            # Extract registrant email
            raw_email = w.get("registrant_email") or w.get("emails")
            registrant_email = _pick_best_email(raw_email)

            # Check if privacy protected
            is_privacy_protected = False
            if raw_email:
                all_emails = (
                    [raw_email] if isinstance(raw_email, str) else list(raw_email)
                )
                is_privacy_protected = all(_is_privacy_proxy(e) for e in all_emails if e)

            # Extract registrant name
            raw_name = (
                w.get("registrant_name")
                or w.get("name")
                or w.get("org")
                or w.get("registrant")
            )
            registrant_name = _pick_best_name(raw_name)

            # Extract registrar
            registrar = w.get("registrar")
            if isinstance(registrar, list):
                registrar = registrar[0] if registrar else None

            logger.info(
                "WHOIS for %s: email=%s name=%s privacy=%s",
                domain,
                registrant_email,
                registrant_name,
                is_privacy_protected,
            )

            return {
                "registrant_email": registrant_email,
                "registrant_name": registrant_name,
                "registrar": str(registrar) if registrar else None,
                "is_privacy_protected": is_privacy_protected,
                "error": None,
            }

        except Exception as exc:  # noqa: BLE001
            error_msg = str(exc)[:200]
            logger.debug("WHOIS lookup failed for %s: %s", domain, error_msg)
            empty_result["error"] = error_msg
            return empty_result
