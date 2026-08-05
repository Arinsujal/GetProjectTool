"""
Design scorer using Gemini Vision API.
Falls back to rule-based scoring when no API key is configured or Gemini fails.
"""
import json
import logging
import re
from typing import Optional

from backend.config import GEMINI_API_KEY

logger = logging.getLogger(__name__)

# Attempt to import Gemini — graceful degradation
try:
    import google.generativeai as genai

    GEMINI_AVAILABLE = True
    logger.debug("Gemini SDK available for design scoring.")
except ImportError:
    GEMINI_AVAILABLE = False
    logger.warning(
        "google-generativeai not installed. Design scoring will use rule-based fallback."
    )

GEMINI_PROMPT = """You are a professional web designer evaluating a restaurant/cafe/bar website screenshot.

Rate the visual design quality from 1 to 10 where:
1-3: Very poor (heavily outdated, cluttered, very hard to read, broken layout)
4-5: Below average (template-like with zero customisation, dated 2000s/2010s design)
6-7: Average (functional but generic, no brand identity, basic template)
8-9: Good (modern, clean, professional, clear hierarchy, good whitespace)
10: Excellent (stunning, memorable, conversion-optimised, strong brand identity)

Business: {business_name}

Analyse specifically:
- Visual hierarchy and layout clarity
- Whitespace usage and breathing room
- Typography (readability, font choices, sizing)
- Colour scheme and contrast
- Mobile impression and responsiveness cues
- Professionalism level
- Call-to-action clarity (booking, menu, contact)
- Brand identity strength
- Overall era of the design

Return ONLY valid JSON with no markdown, no explanation, just the JSON object:
{{"score": <number 1-10>, "era": "<design era like '2008-era', '2015-era', 'modern 2022+'>", "issues": ["specific issue 1", "specific issue 2", "specific issue 3"], "strengths": ["strength 1", "strength 2"]}}
"""


class DesignScorer:
    """
    Analyses website screenshots using Gemini Vision to produce a design quality score.

    If GEMINI_API_KEY is missing or Gemini is unavailable, falls back to a
    rule-based score of 5.0 with no specific issues/strengths.
    """

    def __init__(self) -> None:
        self.model = None
        if GEMINI_AVAILABLE and GEMINI_API_KEY:
            try:
                genai.configure(api_key=GEMINI_API_KEY)
                self.model = genai.GenerativeModel("gemini-2.0-flash")
                logger.info("DesignScorer: Gemini model initialised (gemini-2.0-flash)")
            except Exception as exc:
                logger.warning("Failed to initialise Gemini model: %s", exc)
                self.model = None
        else:
            logger.info(
                "DesignScorer: Running in rule-based fallback mode "
                "(no Gemini key or gemini SDK not installed)"
            )

    def _fallback_result(self, reason: str = "no_gemini") -> dict:
        """Return a default result when Gemini is unavailable."""
        return {
            "score": 5.0,
            "era": "unknown",
            "issues": [],
            "strengths": [],
            "error": reason,
        }

    def _parse_gemini_response(self, response_text: str) -> dict:
        """
        Parse Gemini's JSON response, handling common formatting issues.

        Args:
            response_text: Raw text from the Gemini API.

        Returns:
            Parsed dict with score, era, issues, strengths.
        """
        # Strip markdown code fences if present
        text = response_text.strip()
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
        text = text.strip()

        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            # Try to extract JSON object from surrounding text
            match = re.search(r"\{.*\}", text, re.DOTALL)
            if match:
                try:
                    data = json.loads(match.group())
                except json.JSONDecodeError:
                    logger.warning("Could not parse Gemini JSON: %s", text[:200])
                    return self._fallback_result("json_parse_error")
            else:
                logger.warning("No JSON found in Gemini response: %s", text[:200])
                return self._fallback_result("no_json_in_response")

        # Validate and clamp score
        score = data.get("score", 5.0)
        try:
            score = float(score)
            score = max(1.0, min(10.0, score))
        except (TypeError, ValueError):
            score = 5.0

        return {
            "score": score,
            "era": str(data.get("era", "unknown")),
            "issues": [str(i) for i in data.get("issues", []) if i][:5],
            "strengths": [str(s) for s in data.get("strengths", []) if s][:3],
            "error": None,
        }

    def score_design(
        self, screenshot_bytes: Optional[bytes], business_name: str
    ) -> dict:
        """
        Analyse a website screenshot and return a design quality assessment.

        Args:
            screenshot_bytes: PNG image bytes from ScreenshotCapture,
                              or None if screenshot failed.
            business_name: Name of the business (included in the prompt).

        Returns:
            Dict with keys: score (float 1-10), era (str), issues (list[str]),
            strengths (list[str]), error (str|None).
        """
        if not screenshot_bytes:
            logger.debug("No screenshot bytes — using fallback score for %s", business_name)
            return self._fallback_result("no_screenshot")

        if not self.model:
            return self._fallback_result("no_gemini_model")

        try:
            import PIL.Image
            import io

            # Convert bytes to PIL Image for Gemini
            image = PIL.Image.open(io.BytesIO(screenshot_bytes))

            prompt = GEMINI_PROMPT.format(business_name=business_name)

            logger.info("Scoring design with Gemini Vision for: %s", business_name)
            response = self.model.generate_content(
                [prompt, image],
                generation_config={
                    "temperature": 0.2,
                    "max_output_tokens": 512,
                },
            )

            if not response or not response.text:
                logger.warning("Empty Gemini response for %s", business_name)
                return self._fallback_result("empty_response")

            result = self._parse_gemini_response(response.text)
            logger.info(
                "Design score for %s: %.1f/10 (%s)",
                business_name,
                result["score"],
                result.get("era", ""),
            )
            return result

        except ImportError:
            logger.warning("Pillow not installed — cannot process screenshots for Gemini")
            return self._fallback_result("pillow_missing")
        except Exception as exc:  # noqa: BLE001
            logger.warning("Gemini Vision error for %s: %s", business_name, exc)
            return self._fallback_result(str(exc)[:100])
