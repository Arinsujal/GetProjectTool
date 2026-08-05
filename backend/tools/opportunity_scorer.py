"""
Opportunity scorer for GetProject.
Calculates an opportunity score (0-100) from audit data and generates
personalized pitch angles for freelance outreach.
"""
import logging
from typing import Optional

logger = logging.getLogger(__name__)


class OpportunityScorer:
    """Calculates how good a freelance opportunity a business represents."""

    # Template CMS platforms that indicate a non-custom site
    TEMPLATE_CMS = {"wix", "squarespace", "weebly", "godaddy", "jimdo", "wordpress.com"}

    def score(self, audit: dict) -> tuple[float, list[str]]:
        """
        Calculate opportunity score (0–100) and list of specific issues.
        Higher score = better opportunity for freelance web work.

        Args:
            audit: Dict with website audit data (from WebsiteAudit model).

        Returns:
            (score, issues_list) where issues are human-readable strings.
        """
        issues: list[str] = []

        # No website at all — maximum opportunity
        if not audit.get("has_website", True):
            return 100.0, ["Business has no website — critical freelance opportunity"]

        score = 0.0

        # --- Performance score (25% weight) ---
        perf = audit.get("performance_score")
        if perf is not None:
            contribution = (100 - perf) * 0.25
            score += contribution
            if perf < 30:
                issues.append(
                    f"PageSpeed score {perf:.0f}/100 — critically slow, "
                    f"likely takes 8-12s to load on mobile"
                )
            elif perf < 50:
                issues.append(
                    f"PageSpeed score {perf:.0f}/100 — slow load times "
                    f"(estimated 4-8s on mobile)"
                )
            elif perf < 70:
                issues.append(
                    f"PageSpeed score {perf:.0f}/100 — below average performance"
                )
        else:
            # No perf data — assume average weakness
            score += 12.5

        # --- Design score from Gemini Vision (30% weight) ---
        design = audit.get("design_score")
        era = audit.get("design_era", "")
        if design is not None:
            contribution = (10 - design) * 10 * 0.30
            score += contribution
            if design <= 3:
                era_str = f" ({era})" if era else ""
                issues.append(
                    f"Design rated {design}/10{era_str} — outdated, unprofessional appearance"
                )
            elif design <= 5:
                era_str = f" ({era})" if era else ""
                issues.append(
                    f"Design rated {design}/10{era_str} — generic template, "
                    f"not memorable or brand-aligned"
                )
            elif design <= 7:
                issues.append(
                    f"Design rated {design}/10 — functional but lacks modern polish"
                )
        else:
            # No design data — assume moderate weakness
            score += 15.0

        # --- SEO score (20% weight) ---
        seo = audit.get("seo_score")
        if seo is not None:
            contribution = (100 - seo) * 0.20
            score += contribution
            if seo < 50:
                issues.append(
                    f"SEO score {seo:.0f}/100 — poor search visibility, "
                    f"missing meta tags and structured data"
                )
            elif seo < 70:
                issues.append(
                    f"SEO score {seo:.0f}/100 — below average, "
                    f"missing meta descriptions or heading structure"
                )
        else:
            score += 10.0

        # --- Accessibility score (15% weight) ---
        accessibility = audit.get("accessibility_score")
        if accessibility is not None:
            contribution = (100 - accessibility) * 0.15
            score += contribution
            if accessibility < 60:
                issues.append(
                    f"Accessibility score {accessibility:.0f}/100 — "
                    f"significant barriers for disabled users"
                )

        # --- Bonus flags (10% total) ---
        cms = (audit.get("cms_detected") or "").lower()
        if any(t in cms for t in self.TEMPLATE_CMS):
            score += 8
            issues.append(
                f"Built on {audit.get('cms_detected')} — template site limits "
                f"brand differentiation and custom functionality"
            )

        if not audit.get("has_ssl", True):
            score += 7
            issues.append(
                "No SSL/HTTPS — browsers show 'Not Secure' warning to all visitors"
            )

        if not audit.get("is_mobile_friendly", True):
            score += 5
            issues.append(
                "Not mobile-optimised — over 60% of restaurant searches are on mobile"
            )

        if not audit.get("meta_description_present", True):
            score += 3
            issues.append("Missing meta descriptions — hurts Google search click-through rate")

        final_score = round(min(100.0, score), 1)
        return final_score, issues

    def generate_pitch_angle(
        self,
        business_name: str,
        audit: dict,
        score: float,
        issues: list[str],
    ) -> str:
        """
        Generate a personalized, specific pitch angle for this business.
        Based on the actual issues found, not generic boilerplate.

        Returns a 1-2 sentence pitch string.
        """
        if not audit.get("has_website", True):
            return (
                f"Hi! I noticed {business_name} doesn't have a website yet — "
                f"in today's market, 81% of customers research restaurants online before visiting. "
                f"I'd love to build you a beautiful, fast website that drives more reservations."
            )

        perf = audit.get("performance_score")
        design = audit.get("design_score")
        seo = audit.get("seo_score")
        has_ssl = audit.get("has_ssl", True)
        cms = (audit.get("cms_detected") or "").lower()

        # Pick the 2 most impactful issues for the pitch
        if perf is not None and perf < 40:
            metric_line = (
                f"your site scores {perf:.0f}/100 on Google's speed test — "
                f"research shows 53% of mobile visitors abandon slow sites within 3 seconds"
            )
            action_line = (
                "A modern, performance-optimised redesign could meaningfully increase your covers and online enquiries."
            )
        elif design is not None and design <= 4:
            metric_line = (
                f"your website's current design doesn't reflect the quality of your business"
            )
            action_line = (
                "A fresh, professional redesign would make a stronger first impression and convert more visitors into customers."
            )
        elif seo is not None and seo < 50:
            metric_line = (
                f"your site's SEO score is {seo:.0f}/100, making it harder for locals to find you on Google"
            )
            action_line = (
                "Better SEO combined with a refreshed design could drive significantly more organic traffic to your door."
            )
        elif not has_ssl:
            metric_line = (
                "your site currently shows a 'Not Secure' warning in browsers, which reduces customer trust"
            )
            action_line = (
                "A quick upgrade to HTTPS plus a modern redesign would reassure visitors and improve your Google ranking."
            )
        elif any(t in cms for t in self.TEMPLATE_CMS):
            cms_name = audit.get("cms_detected", "a template builder")
            metric_line = (
                f"your site is built on {cms_name}, which limits what you can do with design and functionality"
            )
            action_line = (
                "A custom-built site would give you full control over your brand, online ordering, and reservations."
            )
        else:
            # Generic fallback for moderate scores
            metric_line = (
                f"I noticed a few performance and design improvements that could help {business_name} attract more customers online"
            )
            action_line = (
                "I specialise in high-converting websites for restaurants and cafes — happy to share some ideas."
            )

        return f"Hi! I noticed {metric_line}. {action_line}"
