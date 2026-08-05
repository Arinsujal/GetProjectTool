"""
PageSpeed Insights analyzer — fetches Google PageSpeed scores and Core Web Vitals.
Falls back gracefully when no API key is configured.
"""
import logging
from typing import Optional

import requests

from backend.config import PAGESPEED_API_KEY

logger = logging.getLogger(__name__)

PAGESPEED_BASE_URL = "https://www.googleapis.com/pagespeedonline/v5/runPagespeed"

# Category keys in the Lighthouse response
LIGHTHOUSE_CATEGORIES = {
    "performance": "performance_score",
    "seo": "seo_score",
    "accessibility": "accessibility_score",
    "best-practices": "best_practices_score",
}

# Audit IDs for specific web vitals
AUDIT_IDS = {
    "first-contentful-paint": "fcp_seconds",
    "largest-contentful-paint": "lcp_seconds",
    "cumulative-layout-shift": "cls_score",
    "speed-index": "speed_index_seconds",
    "interactive": "time_to_interactive_seconds",
}


class PageSpeedAnalyzer:
    """
    Wraps the Google PageSpeed Insights API v5.

    If PAGESPEED_API_KEY is empty, returns a result dict with all
    score fields set to None so the pipeline can continue without scores.
    """

    def __init__(self) -> None:
        self.api_key: str = PAGESPEED_API_KEY
        self.timeout: int = 30

    def _empty_result(self) -> dict:
        """Return an empty result dict with all fields as None."""
        return {
            "performance_score": None,
            "seo_score": None,
            "accessibility_score": None,
            "best_practices_score": None,
            "fcp_seconds": None,
            "lcp_seconds": None,
            "cls_score": None,
            "speed_index_seconds": None,
            "time_to_interactive_seconds": None,
            "page_load_seconds": None,
            "is_mobile_friendly": None,
            "error": None,
        }

    def _parse_response(self, data: dict) -> dict:
        """Extract scores and vitals from the raw PageSpeed API JSON."""
        result = self._empty_result()
        result["error"] = None

        try:
            lighthouse = data.get("lighthouseResult", {})
            categories = lighthouse.get("categories", {})
            audits = lighthouse.get("audits", {})

            # Extract category scores (0.0-1.0 → multiply by 100)
            for category_id, field_name in LIGHTHOUSE_CATEGORIES.items():
                cat_data = categories.get(category_id, {})
                score = cat_data.get("score")
                if score is not None:
                    result[field_name] = round(float(score) * 100, 1)

            # Extract specific audit values (numeric displayValues in seconds)
            for audit_id, field_name in AUDIT_IDS.items():
                audit = audits.get(audit_id, {})
                numeric_value = audit.get("numericValue")
                if numeric_value is not None:
                    # Convert ms to seconds for time-based metrics
                    if field_name in ("fcp_seconds", "lcp_seconds", "speed_index_seconds",
                                      "time_to_interactive_seconds"):
                        result[field_name] = round(float(numeric_value) / 1000, 2)
                    else:
                        result[field_name] = round(float(numeric_value), 3)

            # Use FCP as page_load approximation if available
            if result.get("fcp_seconds") is not None:
                result["page_load_seconds"] = result["fcp_seconds"]

            # Mobile-friendly check from loading experience
            loading_exp = data.get("loadingExperience", {})
            overall = loading_exp.get("overall_category", "")
            if overall in ("FAST", "AVERAGE"):
                result["is_mobile_friendly"] = True
            elif overall == "SLOW":
                result["is_mobile_friendly"] = False

        except Exception as exc:  # noqa: BLE001
            logger.warning("Failed to parse PageSpeed response: %s", exc)

        return result

    def analyze(self, url: str, strategy: str = "mobile") -> dict:
        """
        Run PageSpeed Insights analysis for a URL.

        Args:
            url: Full URL to analyse (must start with http/https).
            strategy: 'mobile' or 'desktop'. Mobile is the primary check.

        Returns:
            Dict with performance_score, seo_score, accessibility_score,
            best_practices_score, fcp_seconds, lcp_seconds, cls_score,
            page_load_seconds, is_mobile_friendly. All may be None on failure.
        """
        if not url:
            return self._empty_result()

        # Ensure URL has a scheme
        if not url.startswith(("http://", "https://")):
            url = "https://" + url

        if not self.api_key:
            logger.info("No PAGESPEED_API_KEY configured — skipping PageSpeed analysis")
            result = self._empty_result()
            result["error"] = "no_api_key"
            return result

        params: dict = {
            "url": url,
            "strategy": strategy,
            "category": ["performance", "seo", "accessibility", "best-practices"],
            "key": self.api_key,
        }

        try:
            logger.info("Running PageSpeed analysis: %s (strategy=%s)", url, strategy)
            response = requests.get(
                PAGESPEED_BASE_URL,
                params=params,
                timeout=self.timeout,
            )

            if response.status_code == 429:
                logger.warning("PageSpeed rate limit hit for %s", url)
                result = self._empty_result()
                result["error"] = "rate_limited"
                return result

            if response.status_code == 400:
                logger.warning("PageSpeed bad request for %s: %s", url, response.text[:200])
                result = self._empty_result()
                result["error"] = "bad_url"
                return result

            if response.status_code != 200:
                logger.warning(
                    "PageSpeed returned HTTP %d for %s", response.status_code, url
                )
                result = self._empty_result()
                result["error"] = f"http_{response.status_code}"
                return result

            data = response.json()
            parsed = self._parse_response(data)
            logger.info(
                "PageSpeed scores for %s: perf=%.0f seo=%.0f acc=%.0f",
                url,
                parsed.get("performance_score") or 0,
                parsed.get("seo_score") or 0,
                parsed.get("accessibility_score") or 0,
            )
            return parsed

        except requests.exceptions.Timeout:
            logger.warning("PageSpeed timed out for %s", url)
            result = self._empty_result()
            result["error"] = "timeout"
            return result

        except requests.exceptions.ConnectionError as exc:
            logger.warning("PageSpeed connection error for %s: %s", url, exc)
            result = self._empty_result()
            result["error"] = "connection_error"
            return result

        except Exception as exc:  # noqa: BLE001
            logger.error("Unexpected PageSpeed error for %s: %s", url, exc)
            result = self._empty_result()
            result["error"] = str(exc)
            return result

    def analyze_both(self, url: str) -> dict:
        """
        Run both mobile and desktop analyses and return the mobile result
        with desktop scores appended as _desktop suffix fields.

        Args:
            url: URL to analyse.

        Returns:
            Mobile result dict enriched with desktop scores.
        """
        mobile = self.analyze(url, strategy="mobile")
        desktop = self.analyze(url, strategy="desktop")

        # Append desktop scores as separate fields
        for key, value in desktop.items():
            if key != "error":
                mobile[f"{key}_desktop"] = value

        return mobile
