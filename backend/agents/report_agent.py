"""
Report agent — assembles the final Lead object, saves to DB, and exports CSV.
"""
import csv
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from backend.config import EXPORT_DIR
from backend.database.db import DatabaseManager
from backend.models.lead import Lead
from backend.tools.opportunity_scorer import OpportunityScorer
from backend.tools.country_config import TARGET_COUNTRIES

logger = logging.getLogger(__name__)

# CSV columns in canonical export order
CSV_COLUMNS = [
    "lead_id",
    "business_name",
    "country",
    "city",
    "category",
    "website",
    "has_website",
    "opportunity_score",
    "performance_score",
    "design_score",
    "seo_score",
    "has_ssl",
    "cms_detected",
    "main_issues",
    "owner_name",
    "owner_email",
    "email_confidence",
    "phone",
    "address",
    "pitch_angle",
    "run_date",
]


def report_agent(state: dict) -> dict:
    """
    Assemble the final Lead from pipeline state, save to database,
    and mark the business as seen in the deduplication table.

    Reads from state:
        - ``current_business`` (dict)
        - ``current_audit`` (dict)
        - ``verified_email`` (str|None)
        - ``verified_email_confidence`` (float)
        - ``verified_owner_name`` (str|None)
        - ``email_source`` (str)
        - ``mx_valid`` (bool)
        - ``smtp_valid`` (bool|None)
        - ``run_id`` (str)
        - ``target_city`` (str)
        - ``target_country_code`` (str)
        - ``target_country_name`` (str)

    Writes to state:
        - ``completed_leads`` (list[dict]): Appended with new lead.
        - ``current_lead`` (dict): The assembled lead.
    """
    business: Optional[dict] = state.get("current_business", {})
    audit: Optional[dict] = state.get("current_audit", {})

    if not business or not audit:
        logger.warning("report_agent: missing business or audit data")
        return {**state, "current_lead": None}

    business_name = business.get("name", "Unknown")
    country_code = state.get("target_country_code") or business.get("country_code", "")
    country_name = state.get("target_country_name") or TARGET_COUNTRIES.get(country_code, country_code)
    city = state.get("target_city") or business.get("city", "")
    run_id: str = state.get("run_id", "unknown")

    try:
        # Generate pitch angle
        scorer = OpportunityScorer()
        pitch_angle = scorer.generate_pitch_angle(
            business_name=business_name,
            audit=audit,
            score=audit.get("opportunity_score", 0.0),
            issues=audit.get("main_issues", []),
        )

        # Assemble Lead model
        lead = Lead(
            business_name=business_name,
            country=country_name,
            country_code=country_code,
            city=city,
            category=business.get("category", "restaurant"),
            website=audit.get("website") or business.get("website"),
            has_website=audit.get("has_website", False),
            opportunity_score=audit.get("opportunity_score", 0.0),
            performance_score=audit.get("performance_score"),
            design_score=audit.get("design_score"),
            seo_score=audit.get("seo_score"),
            accessibility_score=audit.get("accessibility_score"),
            best_practices_score=audit.get("best_practices_score"),
            has_ssl=audit.get("has_ssl", False),
            cms_detected=audit.get("cms_detected"),
            tech_stack=audit.get("tech_stack", []),
            page_load_seconds=audit.get("page_load_seconds"),
            fcp_seconds=audit.get("fcp_seconds"),
            lcp_seconds=audit.get("lcp_seconds"),
            cls_score=audit.get("cls_score"),
            is_mobile_friendly=audit.get("is_mobile_friendly"),
            meta_description_present=audit.get("meta_description_present", False),
            h1_present=audit.get("h1_present", False),
            has_contact_page=audit.get("has_contact_page", False),
            has_about_page=audit.get("has_about_page", False),
            design_issues=audit.get("design_issues", []),
            design_strengths=audit.get("design_strengths", []),
            design_era=audit.get("design_era"),
            main_issues=audit.get("main_issues", []),
            owner_name=state.get("verified_owner_name"),
            owner_email=state.get("verified_email"),
            email_confidence=state.get("verified_email_confidence", 0.0),
            email_source=state.get("email_source"),
            mx_valid=state.get("mx_valid", False),
            smtp_valid=state.get("smtp_valid"),
            phone=business.get("phone"),
            address=business.get("address"),
            latitude=business.get("latitude"),
            longitude=business.get("longitude"),
            osm_id=business.get("osm_id"),
            pitch_angle=pitch_angle,
            run_id=run_id,
            run_date=datetime.now(timezone.utc),
        )

        lead_dict = lead.to_dict()

        # Persist to database
        with DatabaseManager() as db:
            db.save_lead(lead_dict)
            db.mark_business_seen(business_name, city, country_code)

        logger.info(
            "Lead saved: %s | score=%.1f | email=%s",
            business_name,
            lead.opportunity_score,
            lead.owner_email or "none",
        )

        # Append to completed_leads in state
        completed_leads = list(state.get("completed_leads", []))
        completed_leads.append(lead_dict)

        return {
            **state,
            "completed_leads": completed_leads,
            "current_lead": lead_dict,
        }

    except Exception as exc:  # noqa: BLE001
        logger.error("report_agent failed for %s: %s", business_name, exc, exc_info=True)
        errors = list(state.get("errors", []))
        errors.append(f"report_agent ({business_name}): {exc}")
        return {
            **state,
            "current_lead": None,
            "errors": errors,
        }


def export_to_csv(leads: list[dict], run_id: str) -> Path:
    """
    Export a list of lead dicts to a timestamped CSV file.

    Args:
        leads: List of lead dicts (from Lead.to_dict() or DB rows).
        run_id: Pipeline run ID (used in filename).

    Returns:
        Path to the created CSV file.
    """
    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M")
    filename = f"getproject_leads_{timestamp}.csv"
    csv_path = EXPORT_DIR / filename

    EXPORT_DIR.mkdir(parents=True, exist_ok=True)

    try:
        with open(csv_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(
                f,
                fieldnames=CSV_COLUMNS,
                extrasaction="ignore",  # silently ignore extra fields
            )
            writer.writeheader()

            for lead_dict in leads:
                # Build CSV row from lead dict
                row = {
                    "lead_id": lead_dict.get("id", ""),
                    "business_name": lead_dict.get("business_name", ""),
                    "country": lead_dict.get("country", ""),
                    "city": lead_dict.get("city", ""),
                    "category": lead_dict.get("category", ""),
                    "website": lead_dict.get("website", "") or "",
                    "has_website": str(lead_dict.get("has_website", False)),
                    "opportunity_score": _fmt_float(lead_dict.get("opportunity_score")),
                    "performance_score": _fmt_float(lead_dict.get("performance_score")),
                    "design_score": _fmt_float(lead_dict.get("design_score")),
                    "seo_score": _fmt_float(lead_dict.get("seo_score")),
                    "has_ssl": str(lead_dict.get("has_ssl", False)),
                    "cms_detected": lead_dict.get("cms_detected", "") or "",
                    "main_issues": _fmt_issues(lead_dict.get("main_issues")),
                    "owner_name": lead_dict.get("owner_name", "") or "",
                    "owner_email": lead_dict.get("owner_email", "") or "",
                    "email_confidence": _fmt_float(lead_dict.get("email_confidence")),
                    "phone": lead_dict.get("phone", "") or "",
                    "address": lead_dict.get("address", "") or "",
                    "pitch_angle": lead_dict.get("pitch_angle", "") or "",
                    "run_date": _fmt_date(lead_dict.get("run_date")),
                }
                writer.writerow(row)

        logger.info(
            "CSV exported: %s (%d leads)", csv_path, len(leads)
        )

        # Mark leads as exported in DB
        lead_ids = [str(l.get("id", "")) for l in leads if l.get("id")]
        if lead_ids:
            try:
                with DatabaseManager() as db:
                    db.mark_leads_exported(lead_ids)
            except Exception as exc:
                logger.warning("Failed to mark leads as exported: %s", exc)

        return csv_path

    except Exception as exc:
        logger.error("CSV export failed: %s", exc)
        raise


# ---------------------------------------------------------------------------
# CSV formatting helpers
# ---------------------------------------------------------------------------

def _fmt_float(value) -> str:
    """Format a float value for CSV output."""
    if value is None:
        return ""
    try:
        return str(round(float(value), 1))
    except (TypeError, ValueError):
        return ""


def _fmt_issues(issues) -> str:
    """Format issues list as pipe-separated string."""
    if not issues:
        return ""
    if isinstance(issues, list):
        return " | ".join(str(i) for i in issues if i)
    if isinstance(issues, str):
        # Might be JSON-encoded from DB
        import json

        try:
            parsed = json.loads(issues)
            if isinstance(parsed, list):
                return " | ".join(str(i) for i in parsed if i)
        except (json.JSONDecodeError, TypeError):
            pass
        return issues
    return str(issues)


def _fmt_date(value) -> str:
    """Format a date value for CSV output."""
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.isoformat()
    return str(value)
