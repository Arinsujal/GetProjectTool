"""
Tech stack detection via HTML/header pattern matching.
Does NOT require the Wappalyzer pip package (known install issues).
Uses regex patterns against response headers and HTML source instead.
"""
import logging
import re
from typing import Optional
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Pattern definitions — (name: [regex patterns to search for])
# Searched in: HTML source, script src URLs, response headers combined
# ---------------------------------------------------------------------------
CMS_PATTERNS: dict[str, list[str]] = {
    "WordPress": [r"wp-content", r"wp-includes", r"wordpress", r"/wp-json/"],
    "Wix": [r"wix\.com", r"wixsite\.com", r"X-Wix-Published-Version", r"_wix_"],
    "Squarespace": [r"squarespace\.com", r"sqsp\.net", r"squarespace-cdn"],
    "Shopify": [r"myshopify\.com", r"cdn\.shopify", r"Shopify\.theme"],
    "Webflow": [r"webflow\.com", r"webflow\.io", r"data-wf-"],
    "Joomla": [r"joomla", r"/components/com_", r"Joomla!"],
    "Drupal": [r"drupal\.js", r"drupal\.org", r"Drupal\.settings"],
    "Weebly": [r"weebly\.com", r"weeblysite\.com", r"weebly-apps"],
    "GoDaddy": [r"godaddy\.com", r"secureserver\.net", r"godaddy-website-builder"],
    "Ghost": [r"ghost\.io", r"ghost/api", r"content-api\.ghost"],
    "Magento": [r"magento", r"Mage\.Cookies", r"/skin/frontend/"],
    "PrestaShop": [r"prestashop", r"presta_", r"/themes/classic/"],
}

FRAMEWORK_PATTERNS: dict[str, list[str]] = {
    "Bootstrap": [r"bootstrap\.min\.css", r"bootstrap\.css", r"bootstrap\.bundle"],
    "jQuery": [r"jquery\.min\.js", r"jquery\.js", r"jquery-\d+\.\d+"],
    "React": [r"react\.min\.js", r"react-dom", r"__REACT_DEVTOOLS", r"_reactRoot"],
    "Vue.js": [r"vue\.min\.js", r"vue\.js", r"__vue__", r"data-v-"],
    "Angular": [r"ng-version", r"angular\.min\.js", r"ng-app"],
    "Tailwind": [r"tailwindcss", r"tailwind\.min\.css"],
    "Font Awesome": [r"font-awesome", r"fontawesome"],
    "Google Analytics": [r"google-analytics\.com/analytics\.js", r"gtag\(", r"GA_MEASUREMENT_ID"],
    "Google Tag Manager": [r"googletagmanager\.com/gtm\.js"],
    "Cloudflare": [r"cloudflare\.com", r"__cf_bm", r"cf-ray"],
    "Stripe": [r"js\.stripe\.com", r"stripe\.js"],
    "OpenTable": [r"opentable\.com", r"ot-widget"],
    "Resy": [r"resy\.com", r"resy-widget"],
}

# Template-based CMS platforms — sites using these are freelance opportunities
# because they indicate non-custom design
TEMPLATE_PLATFORMS: set[str] = {
    "Wix",
    "Squarespace",
    "Weebly",
    "GoDaddy",
    "Webflow",
}


class TechStackDetector:
    """
    Detects CMS, frameworks, and libraries by inspecting HTTP response
    headers and HTML source code without external Wappalyzer dependency.
    """

    def __init__(self) -> None:
        self.timeout: int = 12
        self.headers: dict[str, str] = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            )
        }

    def _fetch(self, url: str) -> tuple[str, dict]:
        """
        Fetch the URL and return (html_text, response_headers).
        Returns ('', {}) on failure.
        """
        try:
            resp = requests.get(
                url,
                headers=self.headers,
                timeout=self.timeout,
                allow_redirects=True,
                verify=False,  # some sites have self-signed certs
            )
            return resp.text, dict(resp.headers)
        except Exception as exc:  # noqa: BLE001
            logger.debug("TechStackDetector fetch failed for %s: %s", url, exc)
            return "", {}

    def _search_patterns(self, text: str, patterns: list[str]) -> bool:
        """Return True if any pattern matches (case-insensitive) in text."""
        for pattern in patterns:
            if re.search(pattern, text, re.IGNORECASE):
                return True
        return False

    def _detect_meta_generator(self, soup: BeautifulSoup) -> Optional[str]:
        """Check <meta name='generator'> tag for CMS hints."""
        meta = soup.find("meta", attrs={"name": re.compile("^generator$", re.I)})
        if meta and meta.get("content"):
            content = meta["content"].lower()
            for cms_name in CMS_PATTERNS:
                if cms_name.lower() in content:
                    return cms_name
        return None

    def detect(self, url: str) -> dict:
        """
        Detect CMS, frameworks, and libraries from a website URL.

        Args:
            url: Full URL of the website to analyse.

        Returns:
            Dict with keys:
            - ``cms`` (str|None): Detected CMS name, e.g. 'WordPress'.
            - ``frameworks`` (list[str]): Detected JS/CSS frameworks.
            - ``tech_stack`` (list[str]): Full combined list of detected tech.
            - ``is_template_site`` (bool): True for Wix/Squarespace/Weebly/GoDaddy.
            - ``server`` (str|None): Server header value.
            - ``powered_by`` (str|None): X-Powered-By header value.
        """
        if not url:
            return self._empty_result()

        if not url.startswith(("http://", "https://")):
            url = "https://" + url

        html, response_headers = self._fetch(url)

        # Combine HTML + headers into one searchable string for pattern matching
        headers_text = " ".join(
            f"{k}: {v}" for k, v in response_headers.items()
        )
        combined_text = html + "\n" + headers_text

        # Parse HTML for structured checks
        soup: Optional[BeautifulSoup] = None
        if html:
            try:
                soup = BeautifulSoup(html, "html.parser")
            except Exception:
                soup = None

        # --- CMS detection ---
        detected_cms: Optional[str] = None

        # Check meta generator first (most reliable)
        if soup:
            detected_cms = self._detect_meta_generator(soup)

        # Fall through to pattern matching
        if not detected_cms:
            for cms_name, patterns in CMS_PATTERNS.items():
                if self._search_patterns(combined_text, patterns):
                    detected_cms = cms_name
                    break

        # --- Framework detection ---
        detected_frameworks: list[str] = []
        for fw_name, patterns in FRAMEWORK_PATTERNS.items():
            if self._search_patterns(combined_text, patterns):
                detected_frameworks.append(fw_name)

        # --- Build full tech stack list ---
        tech_stack: list[str] = []
        if detected_cms:
            tech_stack.append(detected_cms)
        tech_stack.extend(detected_frameworks)

        # --- Extract useful header info ---
        server = response_headers.get("Server") or response_headers.get("server")
        powered_by = (
            response_headers.get("X-Powered-By")
            or response_headers.get("x-powered-by")
        )

        # If X-Generator header exists, use it
        x_generator = (
            response_headers.get("X-Generator")
            or response_headers.get("x-generator")
        )
        if x_generator and not detected_cms:
            for cms_name in CMS_PATTERNS:
                if cms_name.lower() in x_generator.lower():
                    detected_cms = cms_name
                    if cms_name not in tech_stack:
                        tech_stack.insert(0, cms_name)
                    break

        is_template_site = detected_cms in TEMPLATE_PLATFORMS if detected_cms else False

        logger.debug(
            "TechStack for %s: cms=%s frameworks=%s is_template=%s",
            url,
            detected_cms,
            detected_frameworks,
            is_template_site,
        )

        return {
            "cms": detected_cms,
            "frameworks": detected_frameworks,
            "tech_stack": tech_stack,
            "is_template_site": is_template_site,
            "server": server,
            "powered_by": powered_by,
        }

    def _empty_result(self) -> dict:
        return {
            "cms": None,
            "frameworks": [],
            "tech_stack": [],
            "is_template_site": False,
            "server": None,
            "powered_by": None,
        }
