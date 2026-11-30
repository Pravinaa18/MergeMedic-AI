"""
MergeMedic AI - Recovery Report Generator

Generates detailed execution traces and recovery reports.

For each run, generates structured JSON traces including:
- Timestamp
- Execution ID
- Previous state
- Current state
- Agent action
- Tool invocation
- Input reference
- Output summary
- Duration
- Result
- Security event if applicable

Allows users to download execution traces and recovery reports.
"""

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional


class ExecutionTrace:
    """Structured trace of an execution run."""
    
    def __init__(self, execution_id: int):
        self.execution_id = execution_id
        self.timestamp = datetime.utcnow()
        self.previous_state: Optional[str] = None
        self.current_state: Optional[str] = None
        self.agent_action: Optional[str] = None
        self.tool_invocation: Optional[str] = None
        self.input_reference: Optional[str] = None
        self.output_summary: Optional[str] = None
        self.duration: float = 0.0
        self.result: Optional[str] = None
        self.security_event: Optional[Dict[str, Any]] = None
        self.states_history: List[Dict[str, Any]] = []
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "execution_id": self.execution_id,
            "timestamp": self.timestamp.isoformat() + "Z",
            "previous_state": self.previous_state,
            "current_state": self.current_state,
            "agent_action": self.agent_action,
            "tool_invocation": self.tool_invocation,
            "input_reference": self.input_reference,
            "output_summary": self.output_summary,
            "duration": self.duration,
            "result": self.result,
            "security_event": self.security_event,
            "states_history": self.states_history,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ExecutionTrace":
        """Create from dictionary."""
        trace = cls(data.get("execution_id", 0))
        trace.previous_state = data.get("previous_state")
        trace.current_state = data.get("current_state")
        trace.agent_action = data.get("agent_action")
        trace.tool_invocation = data.get("tool_invocation")
        trace.input_reference = data.get("input_reference")
        trace.output_summary = data.get("output_summary")
        trace.duration = data.get("duration", 0.0)
        trace.result = data.get("result")
        trace.security_event = data.get("security_event")
        trace.states_history = data.get("states_history", [])
        return trace
    
    def add_state_transition(self, 
                            previous_state: str,
                            current_state: str,
                            agent_action: str,
                            tool_invocation: Optional[str] = None,
                            input_reference: Optional[str] = None,
                            output_summary: Optional[str] = None,
                            security_event: Optional[Dict[str, Any]] = None) -> None:
        """Record a state transition."""
        self.states_history.append({
            "timestamp": self.timestamp.isoformat() + "Z" if self.timestamp else datetime.utcnow().isoformat() + "Z",
            "previous_state": previous_state,
            "current_state": current_state,
            "agent_action": agent_action,
            "tool_invocation": tool_invocation,
            "input_reference": input_reference,
            "output_summary": output_summary,
            "security_event": security_event,
        })
        
        self.previous_state = previous_state
        self.current_state = current_state
        self.agent_action = agent_action
        self.tool_invocation = tool_invocation
        self.input_reference = input_reference
        self.output_summary = output_summary
        if security_event:
            self.security_event = security_event


class RecoveryReport:
    """Recovery report for an execution."""
    
    def __init__(self, execution_id: int):
        self.execution_id = execution_id
        self.generated_at = datetime.utcnow()
        self.final_state: Optional[str] = None
        self.root_cause: Optional[str] = None
        self.patch_applied: Optional[Dict[str, Any]] = None
        self.verification_result: Optional[Dict[str, Any]] = None
        self.security_events: List[Dict[str, Any]] = []
        self.traces: List[ExecutionTrace] = []
        self.notes: str = ""
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "execution_id": self.execution_id,
            "generated_at": self.generated_at.isoformat() + "Z",
            "final_state": self.final_state,
            "root_cause": self.root_cause,
            "patch_applied": self.patch_applied,
            "verification_result": self.verification_result,
            "security_events": self.security_events,
            "traces": [trace.to_dict() for trace in self.traces],
            "notes": self.notes,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "RecoveryReport":
        """Create from dictionary."""
        report = cls(data.get("execution_id", 0))
        report.final_state = data.get("final_state")
        report.root_cause = data.get("root_cause")
        report.patch_applied = data.get("patch_applied")
        report.verification_result = data.get("verification_result")
        report.security_events = data.get("security_events", [])
        report.notes = data.get("notes", "")
        
        traces_data = data.get("traces", [])
        for trace_data in traces_data:
            trace = ExecutionTrace.from_dict(trace_data)
            report.traces.append(trace)
        
        return report
    
    def generate_json(self) -> str:
        """Generate JSON report."""
        return json.dumps(self.to_dict(), indent=2, default=str)
    
    def save(self, file_path: Path) -> None:
        """Save report to file."""
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(self.generate_json())


class ReportGenerator:
    """Generates recovery reports and execution traces."""
    
    def __init__(self):
        pass
    
    def create_report_from_execution(self, execution_record: Dict[str, Any]) -> RecoveryReport:
        """Create a recovery report from an execution database record."""
        report = RecoveryReport(execution_record.get("id", 0))
        
        # Map execution fields to report
        report.final_state = execution_record.get("state")
        report.root_cause = execution_record.get("root_cause")
        report.patch_applied = execution_record.get("patch") 
        # Note: patch field in DB is text, need to parse if needed
        report.verification_result = execution_record.get("verification_results")
        
        # Security events
        security_events = execution_record.get("security_events", [])
        if isinstance(security_events, str):
            report.security_events = json.loads(security_events)
        else:
            report.security_events = security_events or []
        
        return report
    
    def generate_execution_trace(self, execution_id: int, 
                                  state_transitions: List[Dict[str, Any]]) -> ExecutionTrace:
        """Generate an execution trace from state transitions."""
        trace = ExecutionTrace(execution_id)
        
        for transition in state_transitions:
            trace.add_state_transition(
                previous_state=transition.get("previous_state", ""),
                current_state=transition.get("current_state", ""),
                agent_action=transition.get("agent_action", ""),
                tool_invocation=transition.get("tool_invocation"),
                input_reference=transition.get("input_reference"),
                output_summary=transition.get("output_summary"),
                security_event=transition.get("security_event"),
            )
        
        return trace
    
    def get_report_summary(self, report: RecoveryReport) -> str:
        """Get a human-readable summary of the recovery report."""
        lines = [
            f"=== MergeMedic AI Recovery Report ===",
            f"Execution ID: {report.execution_id}",
            f"Generated: {report.generated_at.isoformat()}",
            "",
            f"Final State: {report.final_state or 'N/A'}",
        ]
        
        if report.root_cause:
            lines.append(f"Root Cause: {report.root_cause}")
        
        if report.patch_applied:
            lines.append(f"Patch Applied: {report.patch_applied.get('patch_description', 'N/A')}")
        
        if report.verification_result:
            vr = report.verification_result
            lines.append(f"Verification: {vr.get('status', 'N/A')}")
        
        lines.append("")
        lines.append(f"Security Events: {len(report.security_events)}")
        
        lines.append("")
        lines.append(f"Execution Trace Steps: {len(report.traces)}")
        
        if report.notes:
            lines.append("")
            lines.append(f"Notes: {report.notes}")
        
        return "\n".join(lines)

# Global report generator instance
report_generator = ReportGenerator()