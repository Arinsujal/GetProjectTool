"""
Orchestrator for the GetProject multi-agent pipeline.
Uses LangGraph to define a stateful graph that coordinates discovery, auditing,
contact mining, verification, and reporting.
"""
import uuid
import logging
from datetime import datetime, timezone
from typing import TypedDict, List, Optional, Any

from langgraph.graph import StateGraph, END

from backend.agents.discovery_agent import discovery_agent
from backend.agents.website_audit_agent import website_audit_agent
from backend.agents.contact_mining_agent import contact_mining_agent
from backend.agents.verification_agent import verification_agent
from backend.agents.report_agent import report_agent, export_to_csv
from backend.tools.country_config import TARGET_COUNTRIES, get_random_city
from backend.database.db import DatabaseManager
from backend.config import DB_PATH, LEADS_PER_RUN, MIN_OPPORTUNITY_SCORE

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# State Schema
# ---------------------------------------------------------------------------
class LeadState(TypedDict):
    # Run metadata
    run_id: str
    target_city: str
    target_country_code: str
    target_country_name: str
    leads_needed: int
    min_opportunity_score: float

    # Pipeline data
    candidates: List[dict]
    current_candidate_index: int
    current_business: Optional[dict]
    current_audit: Optional[dict]
    current_contacts: Optional[List[dict]]
    current_lead: Optional[dict]

    # Accumulated results
    completed_leads: List[dict]
    skipped_count: int
    error_count: int

    # Control / Status
    pipeline_complete: bool
    errors: List[str]
    status_message: str


# ---------------------------------------------------------------------------
# Routing and Helper Nodes
# ---------------------------------------------------------------------------
def pick_next_candidate(state: LeadState) -> dict:
    """
    Selects the next business candidate from the list.
    """
    candidates = state.get("candidates", [])
    index = state.get("current_candidate_index", 0)

    if index < len(candidates):
        current = candidates[index]
        logger.info(
            "📍 [%d/%d] Selected candidate: %s",
            index + 1,
            len(candidates),
            current.get("name"),
        )
        return {
            **state,
            "current_business": current,
            "current_candidate_index": index + 1,
            "current_audit": None,
            "current_contacts": None,
            "current_lead": None,
            "status_message": f"Auditing {current.get('name')}...",
        }

    logger.info("🏁 No more candidates available in this discovery list.")
    return {
        **state,
        "current_business": None,
        "current_lead": None,
        "status_message": "Finished processing candidates.",
    }


def should_continue(state: LeadState) -> str:
    """
    Conditional edge: check if we should process another candidate or stop.
    """
    completed = state.get("completed_leads", [])
    needed = state.get("leads_needed", LEADS_PER_RUN)
    current = state.get("current_business")

    if len(completed) >= needed:
        logger.info("🎯 Reached target lead count of %d. Ending pipeline.", needed)
        return "done"

    if current is None:
        logger.info("⚠️ Out of candidates. Ending pipeline.")
        return "done"

    return "continue"


def check_opportunity(state: LeadState) -> str:
    """
    Conditional edge: check if audited site is a good opportunity.
    """
    audit = state.get("current_audit")
    if not audit:
        logger.warning("No audit found, skipping to next candidate.")
        return "skip"

    opportunity_score = audit.get("opportunity_score", 0.0)
    min_score = state.get("min_opportunity_score", MIN_OPPORTUNITY_SCORE)

    if opportunity_score >= min_score:
        logger.info(
            "✅ Opportunity score %.1f matches threshold (>= %.1f). Mining contacts...",
            opportunity_score,
            min_score,
        )
        return "process"

    logger.info(
        "⏭️ Skipping business (score %.1f below threshold %.1f)",
        opportunity_score,
        min_score,
    )
    return "skip"


# ---------------------------------------------------------------------------
# LangGraph Workflow Construction
# ---------------------------------------------------------------------------
def create_pipeline() -> Any:
    """
    Build and compile the LangGraph workflow.
    """
    workflow = StateGraph(LeadState)

    # Add agent nodes
    workflow.add_node("discover", discovery_agent)
    workflow.add_node("pick_next", pick_next_candidate)
    workflow.add_node("audit_website", website_audit_agent)
    workflow.add_node("mine_contacts", contact_mining_agent)
    workflow.add_node("verify", verification_agent)
    workflow.add_node("report", report_agent)

    # Define flow logic
    workflow.set_entry_point("discover")
    workflow.add_edge("discover", "pick_next")

    workflow.add_conditional_edges(
        "pick_next",
        should_continue,
        {
            "continue": "audit_website",
            "done": END,
        },
    )

    workflow.add_conditional_edges(
        "audit_website",
        check_opportunity,
        {
            "process": "mine_contacts",
            "skip": "pick_next",
        },
    )

    workflow.add_edge("mine_contacts", "verify")
    workflow.add_edge("verify", "report")
    workflow.add_edge("report", "pick_next")

    return workflow.compile()


# ---------------------------------------------------------------------------
# Pipeline Entrypoint Runner
# ---------------------------------------------------------------------------
def run_pipeline(
    city: Optional[str] = None,
    country_code: Optional[str] = None,
    count: int = LEADS_PER_RUN,
    min_score: float = MIN_OPPORTUNITY_SCORE,
) -> dict:
    """
    Runs the entire multi-agent lead generation pipeline.
    """
    run_id = str(uuid.uuid4())
    logger.info("🚀 Starting GetProject pipeline run %s", run_id)

    # Pick random location if not supplied
    if not city or not country_code:
        city, country_code = get_random_city(country_code)

    country_name = TARGET_COUNTRIES.get(country_code.upper(), country_code)

    # Initial state definition
    initial_state: LeadState = {
        "run_id": run_id,
        "target_city": city,
        "target_country_code": country_code,
        "target_country_name": country_name,
        "leads_needed": count,
        "min_opportunity_score": min_score,
        "candidates": [],
        "current_candidate_index": 0,
        "current_business": None,
        "current_audit": None,
        "current_contacts": None,
        "current_lead": None,
        "completed_leads": [],
        "skipped_count": 0,
        "error_count": 0,
        "pipeline_complete": False,
        "errors": [],
        "status_message": "Initializing...",
    }

    # Record run startup in database
    try:
        with DatabaseManager(DB_PATH) as db:
            db.create_run(run_id, city, country_name)
    except Exception as e:
        logger.error("Failed to log run startup in DB: %s", e)

    # Compile and execute graph
    app = create_pipeline()
    final_state = app.invoke(initial_state)

    completed_leads = final_state.get("completed_leads", [])
    csv_path = None

    if completed_leads:
        try:
            csv_path = export_to_csv(completed_leads, run_id)
        except Exception as e:
            logger.error("CSV export failed at end of run: %s", e)

    # Update run final status in database
    run_status = "completed" if len(completed_leads) >= count else "partial"
    if not completed_leads and final_state.get("errors"):
        run_status = "failed"

    try:
        with DatabaseManager(DB_PATH) as db:
            db.update_run(
                run_id=run_id,
                status=run_status,
                leads_found=len(completed_leads),
                leads_exported=len(completed_leads) if csv_path else 0,
            )
    except Exception as e:
        logger.error("Failed to update run status in DB: %s", e)

    logger.info(
        "🎉 Run %s finished. Leads found: %d. CSV: %s",
        run_id,
        len(completed_leads),
        csv_path,
    )

    return {
        "run_id": run_id,
        "leads": completed_leads,
        "csv_path": str(csv_path) if csv_path else None,
        "status": run_status,
        "errors": final_state.get("errors", []),
    }
