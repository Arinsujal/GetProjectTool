"""
Website Audit Agent for GetProject.
Audits a business website for performance, design, tech stack,
SEO, and accessibility. Calculates an opportunity score.
"""
import logging
import time
from typing import Optional
import requests

from backend.tools.pagespeed import PageSpeedAnalyzer
from backend.tools.wappalyzer_tool import TechStackDetector
from backend.tools.dns_checker import DNSChecker
from backend.tools.opportunity_scorer import OpportunityScorer
from backend.config import REQUEST_TIMEOUT

logger = logging.getLogger(__name__)

_pagespeed = PageSpeedAnalyzer()
_tech_detector = TechStackDetector()
_dns_checker = DNSChecker()
_scorer = OpportunityScorer()


def website_audit_agent(state: dict) -> dict:
    """
    LangGraph node: audits the current business's website.

    Reads from state:
        - current_business: dict with business info

    Writes to state:
        - current_audit: dict with full audit results + opportunity_score
    """
    business: dict = state.get("current_business", {})
    name = business.get("name", "Unknown")
    website = business.get("website", "")

    logger.info(f"🌐 Auditing website for: {name}")

    audit: dict = {
        "business_name": name,
        "website": website or None,
        "has_website": bool(website),
        "performance_score": None,
        "seo_score": None,
        "accessibility_score": None,
        "best_practices_score": None,
        "has_ssl": False,
        "cms_detected": None,
        "tech_stack": [],
        "design_score": None,
        "design_era": None,
        "design_issues": [],
        "design_strengths": [],
        "page_load_seconds": None,
        "is_mobile_friendly": None,
        "has_contact_page": False,
        "has_about_page": False,
        "meta_description_present": False,
        "h1_present": False,
        "opportunity_score": 100.0,
        "issues": [],
    }

    if not website:
        logger.info(f"   No website found — instant opportunity score: 100")
        audit["opportunity_score"] = 100.0
        audit["issues"] = ["Business has no website — critical freelance opportunity"]
        return {**state, "current_audit": audit}

    # Normalise URL
    if not website.startswith(("http://", "https://")):
        website = "https://" + website

    # --- SSL check ---
    audit["has_ssl"] = website.startswith("https://")
    if not audit["has_ssl"]:
        # Try HTTPS anyway
        https_url = "https://" + website.replace("http://", "")
        try:
            r = requests.head(https_url, timeout=REQUEST_TIMEOUT, allow_redirects=True)
            if r.status_code < 400:
                audit["has_ssl"] = True
                website = https_url
        except Exception:
            pass

    # --- Check website exists ---
    try:
        resp = requests.head(website, timeout=REQUEST_TIMEOUT, allow_redirects=True)
        if resp.status_code >= 400:
            logger.info(f"   Website returned {resp.status_code} — treating as no website")
            audit["has_website"] = False
            audit["website"] = None
            audit["opportunity_score"] = 95.0
            audit["issues"] = [f"Website returns HTTP {resp.status_code} error"]
            return {**state, "current_audit": audit}
    except Exception as e:
        logger.info(f"   Website unreachable: {e} — treating as no website")
        audit["has_website"] = False
        audit["website"] = None
        audit["opportunity_score"] = 90.0
        audit["issues"] = ["Website is unreachable or does not exist"]
        return {**state, "current_audit": audit}

    # --- PageSpeed analysis ---
    try:
        psi = _pagespeed.analyze(website)
        if psi:
            audit["performance_score"] = psi.get("performance")
            audit["seo_score"] = psi.get("seo")
            audit["accessibility_score"] = psi.get("accessibility")
            audit["best_practices_score"] = psi.get("best_practices")
            audit["page_load_seconds"] = psi.get("fcp_seconds")
            audit["is_mobile_friendly"] = psi.get("is_mobile_friendly", True)
            logger.info(
                f"   PSI scores — Perf:{audit['performance_score']}, "
                f"SEO:{audit['seo_score']}, Access:{audit['accessibility_score']}"
            )
    except Exception as e:
        logger.warning(f"   PageSpeed error: {e}")

    # --- Tech stack detection ---
    try:
        tech = _tech_detector.detect(website)
        if tech:
            audit["cms_detected"] = tech.get("cms")
            audit["tech_stack"] = tech.get("frameworks", [])
            if tech.get("cms"):
                audit["tech_stack"].insert(0, tech["cms"])
    except Exception as e:
        logger.warning(f"   Tech detection error: {e}")

    # --- Basic HTML analysis (SEO / structure) ---
    try:
        _run_html_analysis(website, audit)
    except Exception as e:
        logger.warning(f"   HTML analysis error: {e}")

    # --- Screenshot + Gemini Vision design scoring ---
    try:
        _run_design_scoring(website, name, audit)
    except Exception as e:
        logger.warning(f"   Design scoring error: {e}")

    # --- Calculate opportunity score ---
    score, issues = _scorer.score(audit)
    audit["opportunity_score"] = score
    audit["issues"] = issues

    logger.info(f"   Opportunity score: {score}/100 ({len(issues)} issues found)")

    return {**state, "current_audit": audit}


def _run_html_analysis(url: str, audit: dict) -> None:
    """Check basic HTML structure for SEO signals."""
    from bs4 import BeautifulSoup

    try:
        resp = requests.get(url, timeout=REQUEST_TIMEOUT, headers={
            "User-Agent": "Mozilla/5.0 (compatible; GetProject/1.0)"
        })
        soup = BeautifulSoup(resp.text, "html.parser")

        # Meta description
        meta_desc = soup.find("meta", attrs={"name": "description"})
        audit["meta_description_present"] = bool(
            meta_desc and meta_desc.get("content", "").strip()
        )

        # H1 presence
        audit["h1_present"] = bool(soup.find("h1"))

        # Contact / about page links
        links_text = " ".join(
            (a.get("href", "") + " " + a.get_text()).lower()
            for a in soup.find_all("a", href=True)
        )
        audit["has_contact_page"] = any(
            kw in links_text for kw in ("contact", "reach us", "get in touch")
        )
        audit["has_about_page"] = any(
            kw in links_text for kw in ("about", "our story", "who we are")
        )
    except Exception:
        pass


def _run_design_scoring(url: str, name: str, audit: dict) -> None:
    """Take screenshot and score design with Gemini Vision."""
    try:
        from backend.tools.screenshot import ScreenshotCapture
        from backend.tools.design_scorer import DesignScorer

        screenshot_bytes = ScreenshotCapture().capture(url)
        if screenshot_bytes:
            result = DesignScorer().score_design(screenshot_bytes, name)
            if result:
                audit["design_score"] = result.get("score")
                audit["design_era"] = result.get("era")
                audit["design_issues"] = result.get("issues", [])
                audit["design_strengths"] = result.get("strengths", [])
    except ImportError:
        logger.debug("Playwright not available — skipping screenshot/design scoring")
    except Exception as e:
        logger.warning(f"Design scoring failed: {e}")
