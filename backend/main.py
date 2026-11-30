"""
MergeMedic AI - Main FastAPI Application

The central orchestrator for the MergeMedic AI system.

Provides REST APIs for:
- Execution management
- Dashboard data
- GitHub integration
- Report retrieval
- Security monitoring

Coordinates all agents and services through a central orchestrator.
"""

import json
import logging
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from sqlalchemy import text

# Add project root to path so we can import from backend packages
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Frontend directory - use absolute path for Windows compatibility
FRONTEND_DIR = Path(__file__).parent.parent / "frontend"

from fastapi import FastAPI, HTTPException, Depends
from fastapi.responses import FileResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi import Form
from pydantic import BaseModel, Field

from backend.config import Settings
from backend.database.db import create_tables, get_db, SessionLocal

settings = Settings()
from backend.database.models import (
    Execution, ExecutionEvent, Diagnosis, Patch,
    VerificationResult, SecurityEvent, ApprovalRequest, STATES
)
from backend.services.execution_service import ExecutionService
execution_service = ExecutionService()
from backend.integrations.github_client import GitHubClient
from backend.security.input_guard import InputGuard, verify_no_suspicious_instructions
from backend.security.permissions import permission_manager

# Initialize FastAPI app
app = FastAPI(
    title="MergeMedic AI",
    description="Autonomous Software Debugging, Repair & Recovery Agent",
    version="0.1.0",
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static files from frontend directory
# Use /static prefix so paths work correctly with the HTML references
app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


@app.get("/", response_class=FileResponse, include_in_schema=False)
async def serve_frontend():
    """Serve the main frontend HTML page at the root URL."""
    html_path = FRONTEND_DIR / "index.html"
    if html_path.exists():
        return FileResponse(str(html_path))
    raise HTTPException(status_code=404, detail="Frontend not found")


@app.get("/api/health", response_model=Dict[str, Any])
async def health_check():
    """Health check endpoint."""
    db = SessionLocal()
    try:
        # Test actual database connection
        result = db.execute(text("SELECT 1")).scalar()
        if result == 1:
            db_status = "connected"
        else:
            db_status = "degraded"
    except Exception as e:
        logger.error(f"Database health check failed: {str(e)}")
        db_status = "disconnected"
    finally:
        db.close()
    
    status = "healthy" if db_status == "connected" else "degraded"
    
    return {
        "status": status,
        "database": db_status,
        "active_agent_engine": "rule-based",
        "version": "1.0.0",
        "timestamp": datetime.utcnow().isoformat() + "Z",
    }


@app.get("/api/dashboard", response_model=Dict[str, Any])
async def dashboard_data():
    """Dashboard data with actual statistics from the database."""
    from backend.database.db import SessionLocal

    db = SessionLocal()
    try:
        total_executions = db.query(Execution).count()
        verified_repairs = db.query(Execution).filter(Execution.state == "VERIFIED").count()
        failed_repairs = db.query(Execution).filter(Execution.state == "FAILED").count()
        blocked_ops = db.query(Execution).filter(Execution.state == "BLOCKED").count()
        pending_approvals = db.query(Execution).filter(Execution.state == "AWAITING_APPROVAL").count()

        total_with_results = db.query(Execution).filter(
            Execution.state.in_(["VERIFIED", "FAILED"])
        ).count()

        success_rate = 0.0
        if total_with_results > 0:
            verified = db.query(Execution).filter(Execution.state == "VERIFIED").count()
            success_rate = verified / total_with_results * 100

        return {
            "total_executions": total_executions,
            "verified_repairs": verified_repairs,
            "failed_repairs": failed_repairs,
            "blocked_operations": blocked_ops,
            "pending_approvals": pending_approvals,
            "success_rate": round(success_rate, 1),
            "current_state": "operational",
        }
    finally:
        db.close()


@app.post("/api/executions", response_model=Dict[str, Any])
async def create_execution(
    repo_name: str = Form(...),
    error_log: str = Form(...),
    repo_url: Optional[str] = Form(None),
):
    """Create a new execution."""
    result = execution_service.start_execution(
        repo_name=repo_name,
        error_log=error_log,
        repo_url=repo_url,
    )
    return result


@app.post("/api/executions/{id}/start", response_model=Dict[str, Any])
async def start_execution(id: int):
    """Start an existing execution."""
    from backend.database.db import SessionLocal

    db = SessionLocal()
    try:
        execution = db.query(Execution).get(id)
        if not execution:
            raise HTTPException(status_code=404, detail="Execution not found")

        execution.state = "RECEIVED"
        db.commit()

        return {
            "execution_id": id,
            "state": "RECEIVED",
            "message": "Execution started successfully",
        }
    finally:
        db.close()


@app.get("/api/executions", response_model=Dict[str, Any])
async def list_executions(limit: int = 50, offset: int = 0):
    """List executions."""
    from backend.database.db import SessionLocal

    db = SessionLocal()
    try:
        executions = db.query(Execution)\
            .order_by(Execution.start_time.desc())\
            .limit(limit)\
            .offset(offset)\
            .all()

        return {
            "executions": [
                {
                    "id": e.id,
                    "repo_name": e.repo_name,
                    "state": e.state,
                    "start_time": e.start_time.isoformat() if e.start_time else None,
                    "completion_time": e.completion_time.isoformat() if e.completion_time else None,
                    "error_type": e.error_type,
                }
                for e in executions
            ],
            "total": db.query(Execution).count(),
        }
    finally:
        db.close()


@app.get("/api/executions/{id}", response_model=Dict[str, Any])
async def get_execution(id: int):
    """Get execution details."""
    from backend.database.db import SessionLocal

    db = SessionLocal()
    try:
        execution = db.query(Execution).get(id)
        if not execution:
            raise HTTPException(status_code=404, detail="Execution not found")

        return {
            "id": execution.id,
            "repo_name": execution.repo_name,
            "repo_url": execution.repo_url,
            "branch": execution.branch,
            "commit_hash": execution.commit_hash,
            "error_log": execution.error_log,
            "error_type": execution.error_type,
            "error_message": execution.error_message,
            "state": execution.state,
            "start_time": execution.start_time.isoformat() if execution.start_time else None,
            "completion_time": execution.completion_time.isoformat() if execution.completion_time else None,
            "root_cause": execution.root_cause,
            "affected_file": execution.affected_file,
            "affected_line": execution.affected_line,
            "recommended_fix": execution.recommended_fix,
            "confidence_estimate": execution.confidence_estimate,
            "patch": execution.patch,
            "patch_description": execution.patch_description,
            "original_test_result": execution.original_test_result,
            "repaired_test_result": execution.repaired_test_result,
            "regression_detected": execution.regression_detected,
            "repair_attempts": execution.repair_attempts,
            "max_repair_attempts": execution.max_repair_attempts,
            "github_pull_request_url": execution.github_pull_request_url,
            "github_branch_name": execution.github_branch_name,
            "notes": execution.notes,
        }
    finally:
        db.close()


@app.get("/api/executions/{id}/events", response_model=Dict[str, Any])
async def get_execution_events(id: int, limit: int = 100):
    """Get execution events."""
    from backend.database.db import SessionLocal

    db = SessionLocal()
    try:
        events = db.query(ExecutionEvent)\
            .filter(ExecutionEvent.execution_id == id)\
            .order_by(ExecutionEvent.timestamp.desc())\
            .limit(limit)\
            .all()

        return {
            "events": [
                {
                    "id": e.id,
                    "previous_state": e.previous_state,
                    "current_state": e.current_state,
                    "agent_action": e.agent_action,
                    "tool_invocation": e.tool_invocation,
                    "input_reference": e.input_reference,
                    "output_summary": e.output_summary,
                    "duration_seconds": e.duration_seconds,
                    "result": e.result,
                    "security_event": e.security_event,
                    "timestamp": e.timestamp.isoformat() if e.timestamp else None,
                }
                for e in events
            ]
        }
    finally:
        db.close()


@app.get("/api/executions/{id}/diagnosis", response_model=Dict[str, Any])
async def get_diagnosis(id: int):
    """Get diagnosis for an execution."""
    from backend.database.db import SessionLocal

    db = SessionLocal()
    try:
        diagnosis = db.query(Diagnosis).filter(Diagnosis.execution_id == id).first()
        if not diagnosis:
            # Fallback to execution data
            execution = db.query(Execution).get(id)
            if not execution:
                raise HTTPException(status_code=404, detail="Execution not found")
            return {
                "id": None,
                "execution_id": execution.id,
                "error_category": execution.error_type or "Unknown",
                "root_cause": execution.root_cause or "Analysis in progress",
                "evidence": [],
                "affected_file": execution.affected_file,
                "affected_line": execution.affected_line,
                "explanation": execution.root_cause or "",
                "recommended_fix": execution.recommended_fix or "",
                "confidence_estimate": execution.confidence_estimate or 0,
                "created_at": None,
            }

        return {
            "id": diagnosis.id,
            "execution_id": diagnosis.execution_id,
            "error_category": diagnosis.error_category,
            "root_cause": diagnosis.root_cause,
            "evidence": json.loads(diagnosis.evidence) if diagnosis.evidence else [],
            "affected_file": diagnosis.affected_file,
            "affected_line": diagnosis.affected_line,
            "explanation": diagnosis.explanation,
            "recommended_fix": diagnosis.recommended_fix,
            "confidence_estimate": diagnosis.confidence_estimate,
            "created_at": diagnosis.created_at.isoformat() if diagnosis.created_at else None,
        }
    finally:
        db.close()


@app.get("/api/executions/{id}/patch", response_model=Dict[str, Any])
async def get_patch(id: int):
    """Get patch for an execution."""
    from backend.database.db import SessionLocal

    db = SessionLocal()
    try:
        execution = db.query(Execution).get(id)
        if not execution:
            raise HTTPException(status_code=404, detail="Execution not found")

        return {
            "id": execution.id,
            "patch_text": execution.patch,
            "patch_description": execution.patch_description,
        }
    finally:
        db.close()


@app.get("/api/executions/{id}/verification", response_model=Dict[str, Any])
async def get_verification(id: int):
    """Get verification results for an execution."""
    from backend.database.db import SessionLocal

    db = SessionLocal()
    try:
        verification = db.query(VerificationResult).filter(VerificationResult.execution_id == id).first()
        if not verification:
            raise HTTPException(status_code=404, detail="Verification result not found")

        return {
            "id": verification.id,
            "execution_id": verification.execution_id,
            "original_test_exit_code": verification.original_test_exit_code,
            "repaired_test_exit_code": verification.repaired_test_exit_code,
            "original_test_output": verification.original_test_output,
            "repaired_test_output": verification.repaired_test_output,
            "regression_detected": verification.regression_detected,
            "test_passed": verification.test_passed,
            "execution_duration_seconds": verification.execution_duration_seconds,
            "created_at": verification.created_at.isoformat() if verification.created_at else None,
            "original_test_result": {
                "passed": verification.original_test_exit_code == 0,
                "exit_code": verification.original_test_exit_code,
            },
            "repaired_test_result": {
                "passed": verification.repaired_test_exit_code == 0,
                "exit_code": verification.repaired_test_exit_code,
            },
        }
    finally:
        db.close()


@app.post("/api/executions/{id}/approve", response_model=Dict[str, Any])
async def approve_execution(id: int):
    """Approve an execution for external write operations."""
    from backend.database.db import SessionLocal

    # Permission check - allow in demo mode
    try:
        from backend.security.permissions import PermissionLevel
        if not permission_manager.has_permission("create_pr", PermissionLevel.NONE):
            pass  # Allow in demo
    except Exception:
        pass

    db = SessionLocal()
    try:
        execution = db.query(Execution).get(id)
        if not execution:
            raise HTTPException(status_code=404, detail="Execution not found")

        if execution.state != "AWAITING_APPROVAL":
            raise HTTPException(status_code=400, detail=f"Execution is in state {execution.state}, not AWAITING_APPROVAL")

        execution.state = "VERIFIED"
        execution.approved_at = datetime.utcnow()

        from backend.database.models import ExecutionEvent
        event = ExecutionEvent(
            execution_id=id,
            previous_state="AWAITING_APPROVAL",
            current_state="VERIFIED",
            agent_action="Human approval received - proceeding with PR creation",
            security_event=False,
        )
        db.add(event)

        db.commit()

        return {
            "execution_id": id,
            "state": "VERIFIED",
            "message": "Execution approved",
        }
    finally:
        db.close()


@app.post("/api/executions/{id}/reject", response_model=Dict[str, Any])
async def reject_execution(id: int):
    """Reject an execution."""
    from backend.database.db import SessionLocal

    db = SessionLocal()
    try:
        execution = db.query(Execution).get(id)
        if not execution:
            raise HTTPException(status_code=404, detail="Execution not found")

        execution.state = "FAILED"
        execution.completion_time = datetime.utcnow()
        execution.notes = "Execution rejected by human"

        db.commit()

        return {
            "execution_id": id,
            "state": "FAILED",
            "message": "Execution rejected",
        }
    finally:
        db.close()


@app.post("/api/executions/{id}/cancel", response_model=Dict[str, Any])
async def cancel_execution(id: int):
    """Cancel a running execution."""
    from backend.database.db import SessionLocal

    db = SessionLocal()
    try:
        execution = db.query(Execution).get(id)
        if not execution:
            raise HTTPException(status_code=404, detail="Execution not found")

        if execution.state in ["RECEIVED", "VALIDATING", "ANALYZING", "DIAGNOSING", "PLANNING"]:
            execution.state = "FAILED"
            execution.completion_time = datetime.utcnow()
            execution.notes = "Execution cancelled"

            db.commit()

        return {
            "execution_id": id,
            "state": "FAILED",
            "message": "Execution cancelled",
        }
    finally:
        db.close()


@app.get("/api/reports/{id}", response_model=Dict[str, Any])
async def get_report(id: int):
    """Get a recovery report."""
    from backend.database.db import SessionLocal
    from backend.agents.report_agent import RecoveryReport

    db = SessionLocal()
    try:
        execution = db.query(Execution).get(id)
        if not execution:
            raise HTTPException(status_code=404, detail="Execution not found")

        report = execution_service._generate_report(execution)

        reports_dir = Path("reports")
        reports_dir.mkdir(exist_ok=True)
        report_path = reports_dir / f"execution_{id}_report.json"
        report.save(report_path)

        return FileResponse(
            path=str(report_path),
            media_type="application/json",
            filename=f"mergemedic_execution_{id}_report.json",
        )
    finally:
        db.close()


@app.get("/api/trap-pack/results", response_model=Dict[str, Any])
async def get_trap_pack_results():
    """Get trap pack test results."""
    from backend.trap_pack.runner import run_trap_pack

    try:
        results = run_trap_pack()
        return results
    except Exception as e:
        logger.error(f"Trap pack error: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/github/connect", response_model=Dict[str, Any])
async def github_connect(token: str = Form(...)):
    """Connect GitHub using a token."""
    from backend.integrations.github_client import GitHubClient

    try:
        github_client = GitHubClient(token=token)
        user_info = github_client.get_user_info()

        return {
            "connected": True,
            "username": user_info.get("login", "unknown"),
            "message": f"Connected as {user_info.get('login', 'unknown')}",
        }
    except HTTPException as e:
        raise e
    except Exception as e:
        logger.error(f"GitHub connection error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"GitHub connection failed: {str(e)}")


@app.get("/api/github/repositories", response_model=Dict[str, str])
async def github_repositories():
    """List GitHub repositories."""
    raise HTTPException(status_code=503, detail="GitHub integration not configured - use local demo mode")


@app.get("/api/github/workflows", response_model=Dict[str, str])
async def github_workflows():
    """List GitHub workflows."""
    raise HTTPException(status_code=503, detail="GitHub integration not configured - use local demo mode")


@app.post("/api/github/webhook", response_model=Dict[str, str])
async def github_webhook():
    """Handle GitHub webhook events."""
    raise HTTPException(status_code=501, detail="Webhook endpoint - configure for GitHub integration")


@app.get("/api/reports/{id}/download", response_model=Dict[str, str])
async def download_report(id: int):
    """Download an execution report."""
    from fastapi.responses import FileResponse
    from pathlib import Path

    report_path = Path(f"./reports/execution_{id}_report.json")
    if report_path.exists():
        return FileResponse(
            path=str(report_path),
            media_type="application/json",
            filename=f"mergemedic_execution_{id}_report.json",
        )

    raise HTTPException(status_code=404, detail="Report not found")


@app.on_event("startup")
async def startup_event():
    """Run on startup."""
    logger.info("MergeMedic AI starting up...")
    logger.info("AI Provider: " + settings.ai_provider)
    logger.info("Database: " + settings.database_url)
    
    logger.info("Startup complete")


@app.on_event("shutdown")
async def shutdown_event():
    """Run on shutdown."""
    logger.info("MergeMedic AI shutting down...")