"""
Screenshot capture using Playwright.
Playwright is optional — if not installed, all methods return None
so the pipeline continues without design screenshots.
"""
import logging
from typing import Optional

logger = logging.getLogger(__name__)

# Attempt to import Playwright — graceful degradation if missing
try:
    from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeout

    PLAYWRIGHT_AVAILABLE = True
    logger.debug("Playwright is available for screenshot capture.")
except ImportError:
    PLAYWRIGHT_AVAILABLE = False
    logger.warning(
        "Playwright not installed. Screenshot capture will be disabled. "
        "Install with: pip install playwright && playwright install chromium"
    )


# Selectors to try clicking for cookie/GDPR banners
COOKIE_ACCEPT_SELECTORS = [
    "button[id*='accept']",
    "button[class*='accept']",
    "button[id*='cookie']",
    "button[class*='cookie']",
    "a[id*='accept']",
    "a[class*='accept']",
    "[aria-label*='accept']",
    "[aria-label*='Accept']",
    "button:has-text('Accept')",
    "button:has-text('Accept All')",
    "button:has-text('I agree')",
    "button:has-text('OK')",
    "button:has-text('Got it')",
    ".cookie-accept",
    "#cookie-accept",
    "#acceptCookies",
]


class ScreenshotCapture:
    """
    Captures full-page screenshots using Playwright Chromium.

    If Playwright is not installed, all methods silently return None
    and the rest of the pipeline continues without design scoring.
    """

    def __init__(self) -> None:
        self.viewport_width = 1440
        self.viewport_height = 900
        self.page_timeout_ms = 30_000  # 30 seconds

    def _dismiss_cookie_banner(self, page: "Page") -> None:  # type: ignore[name-defined]
        """Attempt to click any visible cookie consent button."""
        for selector in COOKIE_ACCEPT_SELECTORS:
            try:
                btn = page.query_selector(selector)
                if btn and btn.is_visible():
                    btn.click(timeout=2000)
                    page.wait_for_timeout(500)
                    logger.debug("Clicked cookie banner: %s", selector)
                    return
            except Exception:
                continue

    def capture(self, url: str) -> Optional[bytes]:
        """
        Capture a 1440×900 PNG screenshot of the given URL.

        Args:
            url: Full URL to screenshot (must start with http/https).

        Returns:
            PNG image bytes, or None if capture failed or Playwright missing.
        """
        if not PLAYWRIGHT_AVAILABLE:
            return None

        if not url:
            return None

        if not url.startswith(("http://", "https://")):
            url = "https://" + url

        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(
                    headless=True,
                    args=[
                        "--no-sandbox",
                        "--disable-dev-shm-usage",
                        "--disable-gpu",
                        "--disable-web-security",
                        "--block-new-web-contents",
                    ],
                )
                context = browser.new_context(
                    viewport={
                        "width": self.viewport_width,
                        "height": self.viewport_height,
                    },
                    user_agent=(
                        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                        "AppleWebKit/537.36 (KHTML, like Gecko) "
                        "Chrome/120.0.0.0 Safari/537.36"
                    ),
                    # Block ads and tracking to speed up load
                    extra_http_headers={
                        "Accept-Language": "en-US,en;q=0.9",
                    },
                )

                # Block resource types that slow down screenshots
                def _block_resources(route, request):
                    blocked_types = {"image", "media", "font"}
                    blocked_domains = {
                        "doubleclick.net",
                        "googlesyndication.com",
                        "googleadservices.com",
                        "facebook.com",
                        "hotjar.com",
                    }
                    resource_type = request.resource_type
                    url_lower = request.url.lower()
                    # Allow images from the main domain
                    if resource_type == "image" and url.split("/")[2] in url_lower:
                        route.continue_()
                        return
                    if resource_type in blocked_types:
                        route.abort()
                        return
                    for domain in blocked_domains:
                        if domain in url_lower:
                            route.abort()
                            return
                    route.continue_()

                page = context.new_page()

                # Only block ads/trackers, allow images for screenshot quality
                try:
                    page.route("**/*", _block_resources)
                except Exception:
                    pass

                try:
                    page.goto(
                        url,
                        timeout=self.page_timeout_ms,
                        wait_until="domcontentloaded",
                    )
                except PlaywrightTimeout:
                    logger.warning("Page load timed out for %s — attempting screenshot anyway", url)

                # Wait a moment for dynamic content
                try:
                    page.wait_for_timeout(1500)
                except Exception:
                    pass

                # Try to dismiss cookie banners
                self._dismiss_cookie_banner(page)
                try:
                    page.wait_for_timeout(500)
                except Exception:
                    pass

                # Take the screenshot
                screenshot_bytes = page.screenshot(
                    type="png",
                    full_page=False,  # viewport only — faster, still representative
                    clip={
                        "x": 0,
                        "y": 0,
                        "width": self.viewport_width,
                        "height": self.viewport_height,
                    },
                )

                browser.close()
                logger.info("Screenshot captured for %s (%d bytes)", url, len(screenshot_bytes))
                return screenshot_bytes

        except PlaywrightTimeout:
            logger.warning("Screenshot timed out for %s", url)
            return None
        except Exception as exc:  # noqa: BLE001
            logger.warning("Screenshot failed for %s: %s", url, exc)
            return None

    def capture_to_file(self, url: str, output_path: str) -> bool:
        """
        Capture and save screenshot to a file.

        Args:
            url: URL to screenshot.
            output_path: Absolute path to save the PNG file.

        Returns:
            True if saved successfully, False otherwise.
        """
        screenshot = self.capture(url)
        if screenshot is None:
            return False
        try:
            from pathlib import Path

            Path(output_path).parent.mkdir(parents=True, exist_ok=True)
            Path(output_path).write_bytes(screenshot)
            logger.info("Screenshot saved to %s", output_path)
            return True
        except Exception as exc:
            logger.error("Failed to save screenshot to %s: %s", output_path, exc)
            return False
