"""
Email scraper — extracts owner/business emails from websites.
Checks multiple page paths and handles obfuscated email patterns.
"""
import logging
import re
from typing import Optional
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup, Tag

logger = logging.getLogger(__name__)

# Email regex — matches standard email formats
EMAIL_REGEX = re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,7}\b")

# Obfuscated email patterns (e.g. "name [at] domain [dot] com")
OBFUSCATED_PATTERNS = [
    re.compile(r"([A-Za-z0-9._%+\-]+)\s*[\[\(]at[\]\)]\s*([A-Za-z0-9.\-]+)\s*[\[\(]dot[\]\)]\s*([A-Za-z]{2,7})", re.IGNORECASE),
    re.compile(r"([A-Za-z0-9._%+\-]+)\s*@\s*([A-Za-z0-9.\-]+)\s*\.\s*([A-Za-z]{2,7})"),
]

# Generic email prefixes that are NOT owner emails
GENERIC_EMAIL_PREFIXES: set[str] = {
    "info",
    "contact",
    "hello",
    "support",
    "admin",
    "sales",
    "help",
    "noreply",
    "no-reply",
    "team",
    "reservations",
    "reservation",
    "booking",
    "bookings",
    "enquiries",
    "enquiry",
    "enquire",
    "mail",
    "office",
    "service",
    "feedback",
    "webmaster",
    "postmaster",
    "reception",
    "general",
    "press",
    "media",
    "marketing",
    "hr",
    "careers",
    "jobs",
    "invoice",
    "billing",
    "accounts",
    "privacy",
    "legal",
    "abuse",
    "security",
    "events",
    "catering",
}

# Page paths to check for contact info (ordered by likelihood of owner email)
CONTACT_PAGE_PATHS = [
    "/contact",
    "/contact-us",
    "/contacts",
    "/about",
    "/about-us",
    "/our-story",
    "/team",
    "/meet-us",
    "/meet-the-team",
    "/who-we-are",
    "/staff",
    "/owners",
    "/meet-the-owners",
    "/",  # homepage last
]

# Irrelevant domains to exclude from email results
EXCLUDED_EMAIL_DOMAINS = {
    "example.com",
    "test.com",
    "domain.com",
    "yourdomain.com",
    "email.com",
    "sentry.io",
    "sentry.wixpress.com",
    "squarespace.com",
    "wix.com",
    "shopify.com",
    "wordpress.com",
    "godaddy.com",
    "weebly.com",
}


def _is_generic(email: str) -> bool:
    """Return True if the email uses a generic prefix."""
    prefix = email.split("@")[0].lower().strip()
    return prefix in GENERIC_EMAIL_PREFIXES


def _is_excluded_domain(email: str) -> bool:
    """Return True if the email domain is on the excluded list."""
    try:
        domain = email.split("@")[1].lower()
        return any(excl in domain for excl in EXCLUDED_EMAIL_DOMAINS)
    except IndexError:
        return True


def _unescape_obfuscated(text: str) -> list[str]:
    """Extract emails from obfuscated patterns in text."""
    results: list[str] = []
    for pattern in OBFUSCATED_PATTERNS:
        for match in pattern.finditer(text):
            groups = match.groups()
            if len(groups) == 3:
                email = f"{groups[0]}@{groups[1]}.{groups[2]}"
                results.append(email.lower().strip())
    return results


def _find_names_near_email(soup: BeautifulSoup, email: str) -> list[str]:
    """
    Try to find owner names near an email address in the DOM.
    Looks at parent containers and sibling elements.
    """
    names: list[str] = []

    # Find all elements that contain this email
    for element in soup.find_all(string=re.compile(re.escape(email), re.IGNORECASE)):
        parent = element.parent
        if parent is None:
            continue

        # Check sibling text nodes for name patterns
        for sibling in parent.find_all(["strong", "b", "h2", "h3", "h4", "p", "span"]):
            text = sibling.get_text(strip=True)
            # Heuristic: looks like a name if it has 2+ words, each capitalized
            words = text.split()
            if (
                2 <= len(words) <= 5
                and all(w[0].isupper() for w in words if w)
                and not any(
                    keyword in text.lower()
                    for keyword in ["contact", "email", "phone", "address", "copyright"]
                )
            ):
                names.append(text)

        # Check grandparent
        grandparent = parent.parent
        if grandparent:
            for heading in grandparent.find_all(["h1", "h2", "h3", "h4"]):
                text = heading.get_text(strip=True)
                words = text.split()
                if 2 <= len(words) <= 4 and all(w[0].isupper() for w in words if w):
                    names.append(text)

    return list(dict.fromkeys(names))  # deduplicate while preserving order


class EmailScraper:
    """
    Scrapes websites for owner/business email addresses.
    Uses multiple strategies: mailto links, regex, obfuscated patterns.
    Checks multiple page paths (contact, about, team, etc.)
    """

    def __init__(self) -> None:
        self.timeout: int = 8
        self.session = requests.Session()
        self.session.headers.update(
            {
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/120.0.0.0 Safari/537.36"
                ),
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "en-US,en;q=0.5",
            }
        )

    def _fetch_page(self, url: str) -> Optional[str]:
        """Fetch a page and return its HTML text, or None on failure."""
        try:
            resp = self.session.get(url, timeout=self.timeout, verify=False, allow_redirects=True)
            if resp.status_code == 200:
                return resp.text
            return None
        except Exception as exc:
            logger.debug("EmailScraper: failed to fetch %s: %s", url, exc)
            return None

    def _extract_from_html(self, html: str) -> tuple[set[str], list[str]]:
        """
        Extract emails and owner name hints from an HTML page.

        Returns:
            Tuple of (set of emails found, list of name hints).
        """
        emails: set[str] = set()
        name_hints: list[str] = []

        try:
            soup = BeautifulSoup(html, "html.parser")
        except Exception:
            return emails, name_hints

        # 1. Extract from mailto: href links (most reliable)
        for a_tag in soup.find_all("a", href=True):
            href = a_tag["href"]
            if href.startswith("mailto:"):
                raw = href[7:].split("?")[0].strip().lower()
                if raw and "@" in raw:
                    emails.add(raw)

        # 2. Extract from page text via regex
        page_text = soup.get_text(separator=" ")
        for match in EMAIL_REGEX.finditer(page_text):
            emails.add(match.group().lower().strip())

        # 3. Obfuscated emails
        for obf in _unescape_obfuscated(page_text):
            if "@" in obf:
                emails.add(obf)

        # 4. Search in script tags / data attributes for email patterns
        for script in soup.find_all("script"):
            if script.string:
                for match in EMAIL_REGEX.finditer(script.string):
                    emails.add(match.group().lower().strip())

        # 5. Find name hints near emails
        for email in emails:
            hints = _find_names_near_email(soup, email)
            name_hints.extend(hints)

        return emails, name_hints

    def _clean_emails(self, emails: set[str]) -> set[str]:
        """Remove invalid, internal, and excluded domain emails."""
        cleaned: set[str] = set()
        for email in emails:
            email = email.strip().lower()
            if not email or "@" not in email:
                continue
            # Basic format check
            if not EMAIL_REGEX.match(email):
                continue
            # Skip excluded domains
            if _is_excluded_domain(email):
                continue
            # Skip emails with obviously invalid TLDs (very long or numeric)
            try:
                domain_part = email.split("@")[1]
                tld = domain_part.split(".")[-1]
                if len(tld) > 7 or tld.isdigit():
                    continue
            except IndexError:
                continue
            cleaned.add(email)
        return cleaned

    def scrape(self, base_url: str) -> dict:
        """
        Scrape a website for owner/business email addresses.

        Checks homepage, /contact, /about, /team, /our-story, and more pages.
        Prioritises non-generic (owner-looking) emails.

        Args:
            base_url: Base URL of the website to scrape.

        Returns:
            Dict with:
            - ``all_emails`` (list[str]): All valid emails found.
            - ``owner_candidates`` (list[str]): Non-generic, likely owner emails.
            - ``owner_name_hints`` (list[str]): Names found near email addresses.
        """
        if not base_url:
            return {"all_emails": [], "owner_candidates": [], "owner_name_hints": []}

        if not base_url.startswith(("http://", "https://")):
            base_url = "https://" + base_url

        # Normalise base URL
        parsed = urlparse(base_url)
        base = f"{parsed.scheme}://{parsed.netloc}"

        all_emails: set[str] = set()
        all_name_hints: list[str] = []

        for path in CONTACT_PAGE_PATHS:
            page_url = urljoin(base, path)
            html = self._fetch_page(page_url)
            if not html:
                continue

            page_emails, page_names = self._extract_from_html(html)
            all_emails.update(page_emails)
            all_name_hints.extend(page_names)

            # Short-circuit if we already have solid non-generic candidates
            if len([e for e in all_emails if not _is_generic(e)]) >= 2:
                break

        # Clean the raw email set
        clean_emails = self._clean_emails(all_emails)

        # Split into owner candidates and generic
        owner_candidates = sorted(
            [e for e in clean_emails if not _is_generic(e)]
        )
        generic_emails = sorted(
            [e for e in clean_emails if _is_generic(e)]
        )

        # Deduplicate name hints
        unique_hints = list(dict.fromkeys(all_name_hints))

        logger.info(
            "EmailScraper found %d emails (%d non-generic) for %s",
            len(clean_emails),
            len(owner_candidates),
            base_url,
        )

        return {
            "all_emails": list(clean_emails),
            "owner_candidates": owner_candidates,
            "generic_emails": generic_emails,
            "owner_name_hints": unique_hints,
        }
