"""
SQLite database manager for GetProject.
Handles deduplication, lead persistence, and pipeline run tracking.
"""
import hashlib
import json
import logging
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from backend.config import DB_PATH

logger = logging.getLogger(__name__)

# Path to the SQL schema file (same directory as this module)
SCHEMA_PATH = Path(__file__).parent / "schema.sql"


def _utcnow() -> str:
    """Return current UTC time as ISO-8601 string."""
    return datetime.now(timezone.utc).isoformat()


def _hash_business(name: str, city: str) -> str:
    """Generate a SHA-256 hash for (name, city) deduplication key."""
    key = f"{name.strip().lower()}|{city.strip().lower()}"
    return hashlib.sha256(key.encode()).hexdigest()


class DatabaseManager:
    """
    Thread-safe SQLite manager for GetProject.

    Usage as context manager::

        with DatabaseManager() as db:
            if not db.is_business_seen("Blue Bottle Coffee", "San Francisco"):
                db.mark_business_seen("Blue Bottle Coffee", "San Francisco", "US")
    """

    def __init__(self, db_path: Optional[Path] = None) -> None:
        self.db_path: Path = db_path or DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn: Optional[sqlite3.Connection] = None
        self._connect()
        self._create_tables()

    # ------------------------------------------------------------------
    # Connection management
    # ------------------------------------------------------------------

    def _connect(self) -> None:
        """Open the SQLite connection with sensible defaults."""
        self._conn = sqlite3.connect(
            str(self.db_path),
            check_same_thread=False,
            timeout=30,
        )
        self._conn.row_factory = sqlite3.Row
        # Enable WAL mode for better concurrent read/write performance
        self._conn.execute("PRAGMA journal_mode=WAL;")
        self._conn.execute("PRAGMA foreign_keys=ON;")
        logger.debug("Connected to SQLite database at %s", self.db_path)

    def _create_tables(self) -> None:
        """Execute the schema SQL file to create tables if they don't exist."""
        if not SCHEMA_PATH.exists():
            raise FileNotFoundError(f"Schema file not found: {SCHEMA_PATH}")
        schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
        try:
            self._conn.executescript(schema_sql)
            self._conn.commit()
            logger.debug("Database schema applied successfully.")
        except sqlite3.Error as exc:
            logger.error("Failed to apply database schema: %s", exc)
            raise

    def close(self) -> None:
        """Close the database connection."""
        if self._conn:
            try:
                self._conn.close()
            except Exception:
                pass
            finally:
                self._conn = None

    # ------------------------------------------------------------------
    # Context manager support
    # ------------------------------------------------------------------

    def __enter__(self) -> "DatabaseManager":
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        self.close()

    # ------------------------------------------------------------------
    # Deduplication helpers
    # ------------------------------------------------------------------

    def is_business_seen(self, name: str, city: str) -> bool:
        """
        Return True if this (name, city) combination has been processed before.

        Args:
            name: Business name.
            city: City name.

        Returns:
            True if the business was already seen, False otherwise.
        """
        name_hash = _hash_business(name, city)
        try:
            cursor = self._conn.execute(
                "SELECT 1 FROM seen_businesses WHERE name_hash = ? LIMIT 1",
                (name_hash,),
            )
            return cursor.fetchone() is not None
        except sqlite3.Error as exc:
            logger.warning("is_business_seen query failed: %s", exc)
            return False

    def mark_business_seen(self, name: str, city: str, country_code: str = "") -> None:
        """
        Record a business in the deduplication table.

        Args:
            name: Business name.
            city: City name.
            country_code: ISO-2 country code.
        """
        name_hash = _hash_business(name, city)
        try:
            self._conn.execute(
                """
                INSERT OR IGNORE INTO seen_businesses
                    (name_hash, business_name, city, country_code, first_seen_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (name_hash, name, city, country_code, _utcnow()),
            )
            self._conn.commit()
        except sqlite3.Error as exc:
            logger.warning("mark_business_seen failed: %s", exc)

    # ------------------------------------------------------------------
    # Leads CRUD
    # ------------------------------------------------------------------

    def save_lead(self, lead_dict: dict) -> None:
        """
        Insert or replace a lead into the leads table.

        Args:
            lead_dict: Dict representation of a Lead model.
        """

        def _json(val: Any) -> Optional[str]:
            """Serialize list/dict to JSON string, pass through scalars."""
            if val is None:
                return None
            if isinstance(val, (list, dict)):
                return json.dumps(val, ensure_ascii=False)
            return val

        def _bool(val: Any) -> int:
            """Convert truthy value to SQLite integer (0/1)."""
            return 1 if val else 0

        try:
            self._conn.execute(
                """
                INSERT OR REPLACE INTO leads (
                    id, business_name, country, country_code, city, category,
                    website, has_website,
                    opportunity_score, performance_score, design_score,
                    seo_score, accessibility_score, best_practices_score,
                    has_ssl, cms_detected, tech_stack, main_issues, is_mobile_friendly,
                    page_load_seconds, fcp_seconds, lcp_seconds, cls_score,
                    meta_description_present, h1_present,
                    has_contact_page, has_about_page,
                    design_issues, design_strengths, design_era,
                    owner_name, owner_email, email_confidence, email_source,
                    mx_valid, smtp_valid,
                    phone, address, latitude, longitude, osm_id,
                    pitch_angle, run_id, run_date, exported_at
                ) VALUES (
                    :id, :business_name, :country, :country_code, :city, :category,
                    :website, :has_website,
                    :opportunity_score, :performance_score, :design_score,
                    :seo_score, :accessibility_score, :best_practices_score,
                    :has_ssl, :cms_detected, :tech_stack, :main_issues, :is_mobile_friendly,
                    :page_load_seconds, :fcp_seconds, :lcp_seconds, :cls_score,
                    :meta_description_present, :h1_present,
                    :has_contact_page, :has_about_page,
                    :design_issues, :design_strengths, :design_era,
                    :owner_name, :owner_email, :email_confidence, :email_source,
                    :mx_valid, :smtp_valid,
                    :phone, :address, :latitude, :longitude, :osm_id,
                    :pitch_angle, :run_id, :run_date, :exported_at
                )
                """,
                {
                    "id": str(lead_dict.get("id", "")),
                    "business_name": lead_dict.get("business_name", ""),
                    "country": lead_dict.get("country", ""),
                    "country_code": lead_dict.get("country_code", ""),
                    "city": lead_dict.get("city", ""),
                    "category": lead_dict.get("category", ""),
                    "website": lead_dict.get("website"),
                    "has_website": _bool(lead_dict.get("has_website", False)),
                    "opportunity_score": lead_dict.get("opportunity_score", 0.0),
                    "performance_score": lead_dict.get("performance_score"),
                    "design_score": lead_dict.get("design_score"),
                    "seo_score": lead_dict.get("seo_score"),
                    "accessibility_score": lead_dict.get("accessibility_score"),
                    "best_practices_score": lead_dict.get("best_practices_score"),
                    "has_ssl": _bool(lead_dict.get("has_ssl", False)),
                    "cms_detected": lead_dict.get("cms_detected"),
                    "tech_stack": _json(lead_dict.get("tech_stack", [])),
                    "main_issues": _json(lead_dict.get("main_issues", [])),
                    "is_mobile_friendly": lead_dict.get("is_mobile_friendly"),
                    "page_load_seconds": lead_dict.get("page_load_seconds"),
                    "fcp_seconds": lead_dict.get("fcp_seconds"),
                    "lcp_seconds": lead_dict.get("lcp_seconds"),
                    "cls_score": lead_dict.get("cls_score"),
                    "meta_description_present": _bool(
                        lead_dict.get("meta_description_present", False)
                    ),
                    "h1_present": _bool(lead_dict.get("h1_present", False)),
                    "has_contact_page": _bool(lead_dict.get("has_contact_page", False)),
                    "has_about_page": _bool(lead_dict.get("has_about_page", False)),
                    "design_issues": _json(lead_dict.get("design_issues", [])),
                    "design_strengths": _json(lead_dict.get("design_strengths", [])),
                    "design_era": lead_dict.get("design_era"),
                    "owner_name": lead_dict.get("owner_name"),
                    "owner_email": lead_dict.get("owner_email"),
                    "email_confidence": lead_dict.get("email_confidence", 0.0),
                    "email_source": lead_dict.get("email_source"),
                    "mx_valid": _bool(lead_dict.get("mx_valid", False)),
                    "smtp_valid": lead_dict.get("smtp_valid"),
                    "phone": lead_dict.get("phone"),
                    "address": lead_dict.get("address"),
                    "latitude": lead_dict.get("latitude"),
                    "longitude": lead_dict.get("longitude"),
                    "osm_id": lead_dict.get("osm_id"),
                    "pitch_angle": lead_dict.get("pitch_angle", ""),
                    "run_id": lead_dict.get("run_id", ""),
                    "run_date": str(lead_dict.get("run_date", _utcnow())),
                    "exported_at": lead_dict.get("exported_at"),
                },
            )
            self._conn.commit()
            logger.debug("Saved lead: %s", lead_dict.get("business_name"))
        except sqlite3.Error as exc:
            logger.error("save_lead failed for %s: %s", lead_dict.get("business_name"), exc)
            raise

    def get_all_leads(self) -> list[dict]:
        """
        Return all leads as a list of dicts, ordered by opportunity_score desc.
        """
        try:
            cursor = self._conn.execute(
                "SELECT * FROM leads ORDER BY opportunity_score DESC"
            )
            return [dict(row) for row in cursor.fetchall()]
        except sqlite3.Error as exc:
            logger.error("get_all_leads failed: %s", exc)
            return []

    def get_leads_by_run(self, run_id: str) -> list[dict]:
        """
        Return leads for a specific pipeline run.

        Args:
            run_id: UUID string of the run.

        Returns:
            List of lead dicts.
        """
        try:
            cursor = self._conn.execute(
                "SELECT * FROM leads WHERE run_id = ? ORDER BY opportunity_score DESC",
                (run_id,),
            )
            return [dict(row) for row in cursor.fetchall()]
        except sqlite3.Error as exc:
            logger.error("get_leads_by_run failed for run %s: %s", run_id, exc)
            return []

    def get_lead_by_id(self, lead_id: str) -> Optional[dict]:
        """Return a single lead by its UUID, or None if not found."""
        try:
            cursor = self._conn.execute(
                "SELECT * FROM leads WHERE id = ? LIMIT 1", (lead_id,)
            )
            row = cursor.fetchone()
            return dict(row) if row else None
        except sqlite3.Error as exc:
            logger.error("get_lead_by_id failed for %s: %s", lead_id, exc)
            return None

    def get_leads_filtered(
        self,
        country: Optional[str] = None,
        min_score: Optional[float] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[dict]:
        """
        Return leads with optional country and min_score filters.

        Args:
            country: ISO-2 country code filter (optional).
            min_score: Minimum opportunity score filter (optional).
            limit: Maximum rows to return.
            offset: Pagination offset.

        Returns:
            List of lead dicts.
        """
        conditions: list[str] = []
        params: list[Any] = []

        if country:
            conditions.append("country_code = ?")
            params.append(country.upper())
        if min_score is not None:
            conditions.append("opportunity_score >= ?")
            params.append(min_score)

        where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        params.extend([limit, offset])

        try:
            cursor = self._conn.execute(
                f"SELECT * FROM leads {where_clause} ORDER BY opportunity_score DESC LIMIT ? OFFSET ?",
                params,
            )
            return [dict(row) for row in cursor.fetchall()]
        except sqlite3.Error as exc:
            logger.error("get_leads_filtered failed: %s", exc)
            return []

    def mark_leads_exported(self, lead_ids: list[str]) -> None:
        """Set exported_at timestamp for a batch of lead IDs."""
        now = _utcnow()
        try:
            self._conn.executemany(
                "UPDATE leads SET exported_at = ? WHERE id = ?",
                [(now, lid) for lid in lead_ids],
            )
            self._conn.commit()
        except sqlite3.Error as exc:
            logger.error("mark_leads_exported failed: %s", exc)

    # ------------------------------------------------------------------
    # Pipeline run tracking
    # ------------------------------------------------------------------

    def create_run(self, run_id: str, city: str, country: str) -> None:
        """
        Create a new pipeline run record with status 'pending'.

        Args:
            run_id: UUID string for this run.
            city: Target city name.
            country: Target country name or code.
        """
        try:
            self._conn.execute(
                """
                INSERT OR IGNORE INTO pipeline_runs
                    (run_id, started_at, status, target_city, target_country)
                VALUES (?, ?, 'pending', ?, ?)
                """,
                (run_id, _utcnow(), city, country),
            )
            self._conn.commit()
            logger.info("Created pipeline run %s (city=%s, country=%s)", run_id, city, country)
        except sqlite3.Error as exc:
            logger.error("create_run failed: %s", exc)

    def update_run(
        self,
        run_id: str,
        status: str,
        leads_found: int = 0,
        leads_exported: int = 0,
        error_message: Optional[str] = None,
    ) -> None:
        """
        Update the status and statistics for a pipeline run.

        Args:
            run_id: UUID string of the run to update.
            status: New status string ('running', 'completed', 'failed').
            leads_found: Total leads found.
            leads_exported: Leads exported to CSV.
            error_message: Optional error message if status is 'failed'.
        """
        completed_at = _utcnow() if status in ("completed", "failed") else None
        try:
            self._conn.execute(
                """
                UPDATE pipeline_runs
                SET status = ?,
                    completed_at = COALESCE(?, completed_at),
                    leads_found = ?,
                    leads_exported = ?,
                    error_message = COALESCE(?, error_message)
                WHERE run_id = ?
                """,
                (status, completed_at, leads_found, leads_exported, error_message, run_id),
            )
            self._conn.commit()
            logger.info(
                "Updated run %s → status=%s, found=%d, exported=%d",
                run_id,
                status,
                leads_found,
                leads_exported,
            )
        except sqlite3.Error as exc:
            logger.error("update_run failed for %s: %s", run_id, exc)

    def get_run(self, run_id: str) -> Optional[dict]:
        """Return a single pipeline run by ID, or None if not found."""
        try:
            cursor = self._conn.execute(
                "SELECT * FROM pipeline_runs WHERE run_id = ? LIMIT 1", (run_id,)
            )
            row = cursor.fetchone()
            return dict(row) if row else None
        except sqlite3.Error as exc:
            logger.error("get_run failed for %s: %s", run_id, exc)
            return None

    def get_all_runs(self) -> list[dict]:
        """Return all pipeline runs ordered by most recent first."""
        try:
            cursor = self._conn.execute(
                "SELECT * FROM pipeline_runs ORDER BY started_at DESC"
            )
            return [dict(row) for row in cursor.fetchall()]
        except sqlite3.Error as exc:
            logger.error("get_all_runs failed: %s", exc)
            return []

    # ------------------------------------------------------------------
    # Statistics helpers
    # ------------------------------------------------------------------

    def get_stats(self) -> dict:
        """Return aggregate statistics across all runs and leads."""
        try:
            stats: dict = {}
            # Total leads
            row = self._conn.execute("SELECT COUNT(*) as cnt FROM leads").fetchone()
            stats["total_leads"] = row["cnt"] if row else 0

            # Average opportunity score
            row = self._conn.execute(
                "SELECT AVG(opportunity_score) as avg FROM leads"
            ).fetchone()
            stats["avg_opportunity_score"] = round(row["avg"] or 0, 1)

            # Leads per country
            cursor = self._conn.execute(
                "SELECT country_code, COUNT(*) as cnt FROM leads GROUP BY country_code ORDER BY cnt DESC"
            )
            stats["leads_by_country"] = {r["country_code"]: r["cnt"] for r in cursor.fetchall()}

            # Total runs
            row = self._conn.execute("SELECT COUNT(*) as cnt FROM pipeline_runs").fetchone()
            stats["total_runs"] = row["cnt"] if row else 0

            # Leads with emails
            row = self._conn.execute(
                "SELECT COUNT(*) as cnt FROM leads WHERE owner_email IS NOT NULL AND owner_email != ''"
            ).fetchone()
            stats["leads_with_email"] = row["cnt"] if row else 0

            return stats
        except sqlite3.Error as exc:
            logger.error("get_stats failed: %s", exc)
            return {}
