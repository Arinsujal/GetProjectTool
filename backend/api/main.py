"""
FastAPI Server for GetProject.
Exposes endpoints for the React dashboard to browse leads, view stats,
configure, and run the multi-agent pipeline in the background.
"""
import logging
from typing import Optional
from fastapi import FastAPI, BackgroundTasks, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel

from backend.agents.orchestrator import run_pipeline
from backend.database.db import DatabaseManager
from backend.config import DB_PATH, EXPORT_DIR, LEADS_PER_RUN, MIN_OPPORTUNITY_SCORE
from backend.tools.country_config import TARGET_COUNTRIES, get_all_cities

# Configure logging
import sys
try:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("getproject-api")

app = FastAPI(
    title="GetProject API",
    description="Backend API for AI Multi-Agent Lead Generation Tool",
    version="1.0.0",
)

# Enable CORS for the React dashboard (default dev port is 5173)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In dev, allow all. In production, restrict to dashboard url
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory store for tracking active runs
active_runs: dict[str, dict] = {}


# --- Request Models ---
class RunConfig(BaseModel):
    city: Optional[str] = None
    country_code: Optional[str] = None
    count: int = LEADS_PER_RUN
    min_score: float = MIN_OPPORTUNITY_SCORE


# --- Helpers ---
def _run_pipeline_task(run_id: str, city: Optional[str], country_code: Optional[str], count: int, min_score: float):
    """Background task to run the pipeline and update status."""
    active_runs[run_id] = {
        "status": "running",
        "progress": "Running discovery and website audits...",
        "leads_found": 0,
    }
    try:
        result = run_pipeline(
            city=city,
            country_code=country_code,
            count=count,
            min_score=min_score,
        )
        active_runs[run_id] = {
            "status": result["status"],
            "progress": "Run completed successfully." if result["status"] == "completed" else "Run completed partially.",
            "leads_found": len(result["leads"]),
            "csv_path": result["csv_path"],
            "errors": result["errors"],
        }
    except Exception as e:
        logger.error("Error in background pipeline task: %s", e, exc_info=True)
        active_runs[run_id] = {
            "status": "failed",
            "progress": f"Run failed: {str(e)}",
            "leads_found": 0,
            "errors": [str(e)],
        }


# --- Endpoints ---

@app.get("/")
def health_check():
    """Health check endpoint."""
    return {"status": "ok", "app": "GetProject API", "db_connected": True}


@app.post("/run")
def trigger_run(config: RunConfig, background_tasks: BackgroundTasks):
    """Trigger a new pipeline run in the background."""
    import uuid
    run_id = str(uuid.uuid4())
    
    # Initialize run state
    active_runs[run_id] = {
        "status": "pending",
        "progress": "Queued pipeline execution...",
        "leads_found": 0,
    }
    
    # Enqueue task
    background_tasks.add_task(
        _run_pipeline_task,
        run_id,
        config.city,
        config.country_code,
        config.count,
        config.min_score,
    )
    
    return {
        "run_id": run_id,
        "status": "pending",
        "message": "Pipeline run started in background",
    }


@app.get("/runs/{run_id}")
def get_run_status(run_id: str):
    """Get the current progress status of a running pipeline."""
    # Check in-memory store
    if run_id in active_runs:
        return active_runs[run_id]
    
    # Check database as fallback
    try:
        with DatabaseManager(DB_PATH) as db:
            runs = db.get_all_runs()
            for r in runs:
                if r.get("run_id") == run_id:
                    return {
                        "status": r.get("status"),
                        "progress": "Run finished.",
                        "leads_found": r.get("leads_found", 0),
                        "csv_path": None,  # Not stored in run table
                        "errors": [],
                    }
    except Exception:
        pass

    raise HTTPException(status_code=404, detail="Run ID not found")


@app.get("/leads")
def get_leads(
    country: Optional[str] = None,
    min_score: float = 0.0,
    limit: int = 50,
    offset: int = 0,
):
    """Retrieve leads from database with optional filters."""
    try:
        with DatabaseManager(DB_PATH) as db:
            leads = db.get_all_leads()
            
            # Apply filters programmatically (SQLite helper can also do this, but keeping it flexible)
            filtered = leads
            if country:
                filtered = [l for l in filtered if l.get("country", "").lower() == country.lower() or l.get("country_code", "").lower() == country.lower()]
            if min_score > 0:
                filtered = [l for l in filtered if l.get("opportunity_score", 0.0) >= min_score]
                
            # Paginate
            paginated = filtered[offset : offset + limit]
            
            return {
                "total": len(filtered),
                "count": len(paginated),
                "leads": paginated,
            }
    except Exception as e:
        logger.error("Failed to fetch leads: %s", e)
        raise HTTPException(status_code=500, detail="Database read error")


@app.get("/leads/{lead_id}")
def get_lead(lead_id: str):
    """Get a single lead by its unique ID."""
    try:
        with DatabaseManager(DB_PATH) as db:
            leads = db.get_all_leads()
            for l in leads:
                if str(l.get("id")) == lead_id:
                    return l
    except Exception as e:
        logger.error("Error fetching lead: %s", e)
        
    raise HTTPException(status_code=404, detail="Lead not found")


@app.get("/runs")
def get_runs():
    """Retrieve list of previous pipeline runs."""
    try:
        with DatabaseManager(DB_PATH) as db:
            return db.get_all_runs()
    except Exception as e:
        logger.error("Failed to fetch runs: %s", e)
        raise HTTPException(status_code=500, detail="Database read error")


@app.get("/stats")
def get_stats():
    """Get aggregated lead stats for the dashboard."""
    try:
        with DatabaseManager(DB_PATH) as db:
            leads = db.get_all_leads()
            
            total = len(leads)
            if total == 0:
                return {
                    "total_leads": 0,
                    "avg_opportunity_score": 0.0,
                    "high_priority": 0,
                    "leads_by_country": {},
                    "score_distribution": {"critical": 0, "high": 0, "medium": 0, "low": 0},
                }
                
            scores = [l.get("opportunity_score", 0.0) for l in leads]
            avg_score = sum(scores) / len(scores)
            
            # Priority counts
            high_priority = len([s for s in scores if s >= 80])
            
            # Country counts
            countries = {}
            for l in leads:
                c = l.get("country", "Unknown")
                countries[c] = countries.get(c, 0) + 1
                
            # Score distribution
            critical = len([s for s in scores if s >= 80])
            high = len([s for s in scores if 60 <= s < 80])
            medium = len([s for s in scores if 40 <= s < 60])
            low = len([s for s in scores if s < 40])
            
            return {
                "total_leads": total,
                "avg_opportunity_score": round(avg_score, 1),
                "high_priority": high_priority,
                "leads_by_country": countries,
                "score_distribution": {
                    "critical": critical,
                    "high": high,
                    "medium": medium,
                    "low": low,
                },
            }
    except Exception as e:
        logger.error("Failed to aggregate stats: %s", e)
        raise HTTPException(status_code=500, detail="Database aggregate error")


@app.get("/countries")
def get_countries():
    """Get available target countries and their cities."""
    return {
        "countries": TARGET_COUNTRIES,
        "cities": get_all_cities(),
    }


@app.get("/export")
def export_leads(
    country: Optional[str] = None,
    min_score: float = 0.0,
):
    """Export filtered leads to a CSV file and download it."""
    from backend.agents.report_agent import export_to_csv
    import os
    
    try:
        with DatabaseManager(DB_PATH) as db:
            leads = db.get_all_leads()
            
            # Apply filters
            filtered = leads
            if country:
                filtered = [l for l in filtered if l.get("country", "").lower() == country.lower() or l.get("country_code", "").lower() == country.lower()]
            if min_score > 0:
                filtered = [l for l in filtered if l.get("opportunity_score", 0.0) >= min_score]
                
            if not filtered:
                raise HTTPException(status_code=400, detail="No leads found matching filters to export")
                
            # Export to temporary CSV file
            import uuid
            run_id = f"export_{str(uuid.uuid4())[:8]}"
            csv_path = export_to_csv(filtered, run_id)
            
            if not os.path.exists(csv_path):
                raise HTTPException(status_code=500, detail="Failed to generate CSV file")
                
            return FileResponse(
                path=csv_path,
                filename=os.path.basename(csv_path),
                media_type="text/csv"
            )
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error("CSV Export endpoint failed: %s", e)
        raise HTTPException(status_code=500, detail="CSV export processing failed")
