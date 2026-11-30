"""
MergeMedic AI - Execution Service

Manages the lifecycle of repair executions, coordinating between
all agents in the system.

Handles state transitions, agent coordination, and execution tracking.
"""

import json
import logging
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple
from pathlib import Path

from fastapi import HTTPException

from ..database.db import create_tables, get_db
from backend.database.models import (
    Execution, ExecutionEvent, Diagnosis, Patch,
    VerificationResult, SecurityEvent, ApprovalRequest,
    STATES
)
from backend.agents.failure_detector import FailureDetector, FailureInfo
from backend.agents.log_analyzer import LogAnalysisResult, SyntaxErrorAnalyzer
from backend.agents.diagnosis_agent import DiagnosisAgent, RootCauseDiagnosis
from backend.agents.repair_agent import RepairEngine
from backend.agents.verification_agent import VerificationAgent
from backend.agents.report_agent import ExecutionTrace, RecoveryReport, report_generator
from backend.security.input_guard import InputGuard, verify_no_suspicious_instructions
from backend.security.permissions import permission_manager, PermissionLevel
from backend.config import Settings


logger = logging.getLogger(__name__)


class ExecutionService:
    """Service that manages execution lifecycle and agent coordination."""
    
    def __init__(self):
        self.settings = Settings()
        self.detector = FailureDetector()
        self.log_analyzer = LogAnalysisResult()
        self.diagnosis_agent = DiagnosisAgent()
        self.repair_engine = RepairEngine(use_mock=True)  # Default to mock mode
        self.verification_agent = VerificationAgent(timeout_seconds=60)
        self.report_generator = report_generator
        self.input_guard = InputGuard()
        self.permission_mgr = permission_manager
    
    def start_execution(self, 
                        repo_name: str,
                        error_log: str,
                        repo_url: Optional[str] = None,
                        branch: Optional[str] = None,
                        commit_hash: Optional[str] = None) -> Dict[str, Any]:
        """
        Start a new execution run.
        
        Args:
            repo_name: Name of the repository
            error_log: The error/log that triggered the execution
            repo_url: Optional GitHub repository URL
            branch: Optional branch name
            commit_hash: Optional commit hash
            
        Returns:
            Dictionary with execution creation results
        """
        # Sanitize the error log first
        sanitized = self.input_guard.sanitize_input(error_log)
        
        # Create database session
        from ..database.db import SessionLocal
        db = SessionLocal()
        
        try:
            # Create the execution record
            execution = Execution(
                repo_name=repo_name,
                repo_url=repo_url,
                branch=branch,
                commit_hash=commit_hash,
                error_log=error_log,  # Store original, sanitized in separate field if needed
                error_type=None,
                error_message=None,
                state="RECEIVED",
                start_time=datetime.utcnow(),
            )
            
            db.add(execution)
            db.commit()
            db.refresh(execution)
            
            # Record the initial state transition event
            self._record_event(db, execution.id, "RECEIVED", "RECEIVED",
                             "Execution received and queued for processing")
            
            # Begin the workflow
            self._process_execution(db, execution.id)
            
            return {
                "execution_id": execution.id,
                "state": "RECEIVED",
                "message": "Execution started successfully",
            }
            
        except Exception as e:
            db.rollback()
            logger.error(f"Failed to start execution: {str(e)}")
            raise HTTPException(status_code=500, detail=f"Failed to start execution: {str(e)}")
        finally:
            db.close()
    
    def _process_execution(self, db, execution_id: int) -> None:
        """Process an execution through the state machine."""
        from ..database.db import SessionLocal
        
        db = SessionLocal()
        try:
            execution = db.query(Execution).get(execution_id)
            if not execution:
                logger.error(f"Execution {execution_id} not found")
                return
            
            # State machine loop
            while execution.state not in ["VERIFIED", "FAILED", "BLOCKED", "ROLLED_BACK"]:
                previous_state = execution.state
                
                # Transition based on current state
                if execution.state == "RECEIVED":
                    execution = self._transition_validating(db, execution)
                    
                elif execution.state == "VALIDATING":
                    execution = self._transition_analyzing(db, execution)
                    
                elif execution.state == "ANALYZING":
                    execution = self._transition_diagnosing(db, execution)
                    
                elif execution.state == "DIAGNOSING":
                    execution = self._transition_planning(db, execution)
                    
                elif execution.state == "PLANNING":
                    execution = self._transition_patching(db, execution)
                    
                elif execution.state == "PATCHING":
                    execution = self._transition_testing(db, execution)
                    
                elif execution.state == "TESTING":
                    execution = self._transition_verifying(db, execution)
                    
                elif execution.state == "VERIFYING":
                    execution = self._transition_verified(db, execution)
                    
                elif execution.state == "AWAITING_APPROVAL":
                    # Wait for human approval - break out of loop
                    break
                    
                else:
                    logger.warning(f"Unknown state: {execution.state}")
                    break
                
                # Record state transition event
                if previous_state != execution.state:
                    self._record_event(db, execution_id, previous_state, execution.state,
                                     f"Transitioned from {previous_state} to {execution.state}")
                
                db.commit()
            
            # Final status recording
            db.commit()
            
        finally:
            db.close()
    
    def _record_event(self, db, execution_id: int, previous_state: str, 
                      current_state: str, agent_action: str,
                      tool_invocation: Optional[str] = None,
                      input_reference: Optional[str] = None,
                      output_summary: Optional[str] = None,
                      security_event: bool = False) -> ExecutionEvent:
        """Record a state transition event."""
        event = ExecutionEvent(
            execution_id=execution_id,
            previous_state=previous_state,
            current_state=current_state,
            agent_action=agent_action,
            tool_invocation=tool_invocation,
            input_reference=input_reference,
            output_summary=output_summary,
            security_event=security_event,
        )
        db.add(event)
        return event
    
    # State transition methods
    
    def _transition_validating(self, db, execution: Execution) -> Execution:
        """Transition from RECEIVED to VALIDATING."""
        execution.state = "VALIDATING"
        
        # Validate the input - check error log format, repository existence, etc.
        self._validate_input(execution)
        
        return execution
    
    def _validate_input(self, execution: Execution) -> None:
        """Validate the execution input."""
        # Check that we have an error log
        if not execution.error_log or not execution.error_log.strip():
            execution.error_type = "ValidationError"
            execution.error_message = "No error log provided"
            execution.state = "FAILED"
            return
        
        # Check GitHub integration if repo URL provided
        if execution.repo_url:
            # Basic validation - would check connectivity in production
            pass
        
        # If no repo URL and no error log content, mark as blocked
        if not execution.error_log.strip():
            execution.state = "BLOCKED"
    
    def _transition_analyzing(self, db, execution: Execution) -> Execution:
        """Transition from VALIDATING to ANALYZING."""
        execution.state = "ANALYZING"
        
        # Run failure detection
        if execution.error_log:
            failure_info = self.detector.detect(execution.error_log)
            
            # Store detection results
            execution.error_type = failure_info.exception_type
            execution.error_message = failure_info.error_message
            
            # Analyze the most relevant failure
            analysis = self.log_analyzer.analyze(execution.error_log)
            
            # Record analysis results
            execution.root_cause = analysis.get("most_relevant_failure", {}).get("primary_failure")
            execution.affected_file = analysis.get("file_path")
            execution.affected_line = analysis.get("line_number")
        
        return execution
    
    def _resolve_workspace(self, execution: Execution) -> Path:
        """Resolve the workspace path for an execution."""
        repo_name = (execution.repo_name or "").strip().lower().replace(" ", "_")
        base = Path(self.settings.base_dir)
        sample_dir = base / "sample_projects"
        if sample_dir.exists():
            candidate = sample_dir / repo_name
            if candidate.exists():
                return candidate
            for child in sample_dir.iterdir():
                if child.is_dir() and repo_name in child.name.lower():
                    return child
        return Path.cwd()

    def _transition_diagnosing(self, db, execution: Execution) -> Execution:
        """Transition from ANALYZING to DIAGNOSING."""
        execution.state = "DIAGNOSING"
        
        try:
            workspace = self._resolve_workspace(execution)
            source_code = ""
            file_path = execution.affected_file or ""
            
            if not file_path and workspace.exists():
                for py in workspace.glob("*.py"):
                    if not py.name.startswith("test_"):
                        file_path = py.name
                        try:
                            source_code = py.read_text(encoding="utf-8")
                        except Exception:
                            pass
                        break
            
            if file_path and not source_code:
                source_code = self._read_source_code(file_path, workspace) or ""
            
            diagnosis = self.diagnosis_agent.diagnose(
                execution.error_log or "",
                source_code=source_code,
                file_path=file_path or execution.repo_name or "unknown",
            )
            
            execution.root_cause = diagnosis.root_cause
            execution.error_type = diagnosis.error_category or execution.error_type
            execution.evidence = json.dumps(diagnosis.evidence) if diagnosis.evidence else None
            execution.affected_file = diagnosis.affected_file or file_path
            execution.affected_line = diagnosis.affected_line
            execution.recommended_fix = diagnosis.recommended_fix
            execution.confidence_estimate = diagnosis.confidence_estimate
            
            db_diagnosis = Diagnosis(
                execution_id=execution.id,
                error_category=diagnosis.error_category,
                root_cause=diagnosis.root_cause,
                evidence=json.dumps(diagnosis.evidence) if diagnosis.evidence else "[]",
                affected_file=execution.affected_file,
                affected_line=execution.affected_line,
                explanation=diagnosis.explanation,
                recommended_fix=diagnosis.recommended_fix,
                confidence_estimate=diagnosis.confidence_estimate,
            )
            db.add(db_diagnosis)
            
        except Exception as e:
            logger.error(f"Diagnosis failed: {str(e)}")
            execution.root_cause = execution.root_cause or f"Analysis error: {str(e)}"
            execution.recommended_fix = execution.recommended_fix or "Manual review required"
        
        return execution
    
    def _read_source_code(self, file_path: str, repo_workspace: Path) -> Optional[str]:
        """Read source code from the repository workspace."""
        try:
            path = Path(file_path)
            if not path.is_absolute():
                full_path = repo_workspace / path if repo_workspace else Path.cwd() / path
            else:
                full_path = path
            
            if full_path.exists():
                with open(full_path, 'r', encoding='utf-8') as f:
                    return f.read()
        except Exception as e:
            logger.error(f"Failed to read source code: {str(e)}")
        
        return None
    
    def _transition_planning(self, db, execution: Execution) -> Execution:
        """Transition from DIAGNOSING to PLANNING."""
        execution.state = "PLANNING"
        
        # Plan the repair based on the diagnosis
        # This involves generating a patch plan
        # The actual patch generation happens in the PATCHING state
        
        return execution
    
    def _transition_patching(self, db, execution: Execution) -> Execution:
        """Transition from PLANNING to PATCHING."""
        execution.state = "PATCHING"
        
        try:
            import json as _json
            workspace = self._resolve_workspace(execution)
            file_path = execution.affected_file or ""
            
            # Work in a temp copy to avoid modifying originals
            import tempfile, shutil
            temp_dir = Path(tempfile.mkdtemp(prefix="mergemedic_"))
            if workspace.exists() and workspace.is_dir():
                for item in workspace.iterdir():
                    if item.is_file():
                        shutil.copy2(item, temp_dir / item.name)
                    elif item.is_dir() and item.name != "__pycache__":
                        shutil.copytree(item, temp_dir / item.name, dirs_exist_ok=True)
            work_dir = temp_dir
            
            source_code = self._get_source_code_for_repo(work_dir, file_path)
            if not source_code and file_path:
                # try workspace
                source_code = self._read_source_code(file_path, workspace) or ""
            
            repair_result = self.repair_engine.repair(
                execution_id=execution.id,
                error_log=execution.error_log or "",
                source_code=source_code,
                file_path=file_path,
                repo_workspace=work_dir,
            )
            
            patch_data = repair_result.get("patch", {})
            if isinstance(patch_data, dict):
                execution.patch = _json.dumps(patch_data)
                execution.patch_description = patch_data.get("patch_description", "Generated patch")
            else:
                execution.patch = str(patch_data)
                execution.patch_description = "Generated patch"
            
            # Store workspace path for testing (runtime attribute)
            execution._work_dir = str(work_dir)
            
            if not repair_result.get("success", False):
                # Still keep the patch info but mark as needing human
                execution.notes = repair_result.get("error", "Repair had issues")
        
        except Exception as e:
            logger.error(f"Patching failed: {str(e)}")
            execution.notes = f"Patching error: {str(e)}"
        
        return execution
    
    def _get_source_code_for_repo(self, repo_workspace: Path, file_path: str) -> str:
        """Get source code from the repository workspace."""
        try:
            path = Path(file_path)
            if not path.is_absolute():
                full_path = repo_workspace / path
            else:
                full_path = Path(file_path)
            
            if full_path.exists():
                with open(full_path, 'r', encoding='utf-8') as f:
                    return f.read()
        except Exception:
            pass
        
        return ""
    
    def _transition_testing(self, db, execution: Execution) -> Execution:
        """Transition from PATCHING to TESTING."""
        execution.state = "TESTING"
        
        try:
            work_dir = getattr(execution, '_work_dir', None)
            workspace = Path(work_dir) if work_dir else self._resolve_workspace(execution)
            file_path = execution.affected_file or ""
            
            repaired_source = self._read_source_code(file_path, workspace) or ""
            original_source = ""
            backup_dir = workspace / ".mergemedic_backups"
            if backup_dir.exists():
                for orig_file in backup_dir.glob("*.orig"):
                    original_source = orig_file.read_text(encoding="utf-8")
                    break
                if not original_source:
                    for orig_file in backup_dir.glob("*.before_patch"):
                        original_source = orig_file.read_text(encoding="utf-8")
                        break
            
            if not original_source:
                # Use source from original sample
                orig_ws = self._resolve_workspace(execution)
                original_source = self._read_source_code(file_path, orig_ws) or ""
            
            test_results = self.verification_agent.verify(
                execution_id=execution.id,
                original_source=original_source,
                repaired_source=repaired_source,
                test_command=self._get_test_command(execution),
                repo_workspace=workspace,
                regression_tests=self._get_regression_tests(execution),
            )
            
            orig_passed = test_results.get("results", {}).get("original_test", {}).get("passed", False)
            rep_passed = test_results.get("results", {}).get("repaired_test", {}).get("passed", False)
            execution.original_test_result = "passed" if orig_passed else "failed"
            execution.repaired_test_result = "passed" if rep_passed else "failed"
            execution.regression_detected = test_results.get("evaluation", {}).get("regression_detected", False)
            
            # Store verification in DB
            vr = VerificationResult(
                execution_id=execution.id,
                original_test_exit_code=0 if orig_passed else 1,
                repaired_test_exit_code=0 if rep_passed else 1,
                original_test_output=json.dumps(test_results.get("results", {}).get("original_test", {})),
                repaired_test_output=json.dumps(test_results.get("results", {}).get("repaired_test", {})),
                regression_detected=execution.regression_detected,
                test_passed=rep_passed,
            )
            db.add(vr)
            
        except Exception as e:
            logger.error(f"Testing phase error: {str(e)}")
            execution.original_test_result = "failed"
            execution.repaired_test_result = "failed"
            execution.notes = f"Testing error: {str(e)}"
        
        return execution
    
    def _get_test_command(self, execution: Execution) -> str:
        """Get the test command for the execution."""
        # Try to determine test command based on the repository
        # In a real implementation, this would look for pytest, unittest, etc.
        return "python -m pytest"
    
    def _get_regression_tests(self, execution: Execution) -> Optional[List[str]]:
        """Get regression tests for the execution."""
        # Return empty by default - would be configured per project
        return None
    
    def _transition_verifying(self, db, execution: Execution) -> Execution:
        """Transition from TESTING to VERIFYING."""
        execution.state = "VERIFYING"
        
        try:
            evaluation = self._evaluate_verification(execution)
            
            if evaluation["passed"]:
                execution.state = "VERIFIED"
            elif evaluation.get("regression_detected"):
                execution.state = "AWAITING_APPROVAL"
                execution.notes = "Regression detected - human review required before applying patch"
            else:
                # If we have any useful result, send to human approval
                if execution.patch or execution.root_cause or execution.recommended_fix or execution.error_type:
                    execution.state = "AWAITING_APPROVAL"
                    execution.notes = execution.notes or "Patch generated - human review required"
                else:
                    execution.repair_attempts = (execution.repair_attempts or 0) + 1
                    if execution.repair_attempts >= (execution.max_repair_attempts or 2):
                        execution.state = "FAILED"
                        execution.error_message = "Maximum repair attempts exceeded"
                    else:
                        execution.state = "PLANNING"
        except Exception as e:
            logger.error(f"Verification error: {str(e)}")
            if execution.patch or execution.root_cause:
                execution.state = "AWAITING_APPROVAL"
                execution.notes = f"Verification inconclusive: {str(e)}"
            else:
                execution.state = "FAILED"
                execution.error_message = f"Verification error: {str(e)}"
        
        return execution
    
    def _evaluate_verification(self, execution: Execution) -> Dict[str, Any]:
        """Evaluate the verification results."""
        # This mirrors the VerificationAgent._evaluate_verification logic
        original_test = execution.original_test_result
        repaired_test = execution.repaired_test_result
        regression = execution.regression_detected
        
        # Parse string results if needed
        if isinstance(original_test, str):
            original_passed = original_test.lower() == "passed"
        else:
            original_passed = bool(original_test)
        
        if isinstance(repaired_test, str):
            repaired_passed = repaired_test.lower() == "passed"
        else:
            repaired_passed = bool(repaired_test)
        
        # Check: original failure reproduced, patch works, no regression
        original_failure_reproduced = not original_passed  # Original should fail
        patch_works = repaired_passed  # Repair should make it pass
        no_regression = not regression  # No regressions
        
        passed = original_failure_reproduced and patch_works and no_regression
        failed = not (original_failure_reproduced and patch_works)
        regression_detected = not no_regression
        
        return {
            "status": ("verified" if passed else "failed"),
            "passed": passed,
            "failed": failed,
            "regression_detected": regression_detected,
            "original_failure_reproduced": original_failure_reproduced,
            "repaired_test_patches": patch_works,
        }
    
    def _transition_verified(self, db, execution: Execution) -> Execution:
        """Transition from VERIFIED to AWAITING_APPROVAL."""
        execution.state = "AWAITING_APPROVAL"
        
        # Prepare for GitHub PR creation if applicable
        # This requires human approval for external write operations
        
        return execution
    
    def complete_execution(self, execution_id: int, final_state: str, 
                          notes: str = "") -> Dict[str, Any]:
        """Complete an execution with a final state."""
        from ..database.db import SessionLocal
        
        db = SessionLocal()
        try:
            execution = db.query(Execution).get(execution_id)
            if not execution:
                raise HTTPException(status_code=404, detail="Execution not found")
            
            execution.state = final_state
            execution.completion_time = datetime.utcnow()
            execution.notes = notes
            
            db.commit()
            
            # Generate recovery report
            self._generate_report(execution)
            
            return {
                "execution_id": execution_id,
                "final_state": final_state,
                "message": "Execution completed",
            }
            
        except Exception as e:
            db.rollback()
            logger.error(f"Failed to complete execution: {str(e)}")
            raise HTTPException(status_code=500, detail=str(e))
        finally:
            db.close()
    
    def _generate_report(self, execution: Execution) -> None:
        """Generate a recovery report for the execution."""
        try:
            report = report_generator.create_report_from_execution({
                "id": execution.id,
                "state": execution.state,
                "repo_name": execution.repo_name,
                "error_log": execution.error_log,
                "error_type": execution.error_type,
                "error_message": execution.error_message,
                "root_cause": execution.root_cause,
                "affected_file": execution.affected_file,
                "affected_line": execution.affected_line,
                "recommended_fix": execution.recommended_fix,
                "confidence_estimate": execution.confidence_estimate,
                "patch": execution.patch,
                "original_test_result": execution.original_test_result,
                "repaired_test_result": execution.repaired_test_result,
                "regression_detected": execution.regression_detected,
                "security_events": json.dumps(execution.security_events) if execution.security_events else None,
            })
            
            # Save report to file
            reports_dir = Path("reports")
            reports_dir.mkdir(exist_ok=True)
            report_path = reports_dir / f"execution_{execution.id}_report.json"
            report.save(report_path)
            
            logger.info(f"Generated recovery report: {report_path}")
            
        except Exception as e:
            logger.error(f"Failed to generate report: {str(e)}")