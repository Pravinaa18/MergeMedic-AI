"""
MergeMedic AI - Database Models

SQLAlchemy models for the application.
"""

from datetime import datetime
from sqlalchemy import (
    Column,
    Integer,
    String,
    Text,
    DateTime,
    Boolean,
    Float,
    ForeignKey,
    Index,
)
from sqlalchemy.orm import relationship, declarative_base

Base = declarative_base()


# Execution state constants
STATES = [
    "RECEIVED",
    "VALIDATING",
    "ANALYZING",
    "DIAGNOSING",
    "PLANNING",
    "PATCHING",
    "TESTING",
    "VERIFYING",
    "VERIFIED",
    "AWAITING_APPROVAL",
    "FAILED",
    "BLOCKED",
    "NEEDS_HUMAN",
    "ROLLED_BACK",
]


class Execution(Base):
    """Model representing a repair execution run."""
    
    __tablename__ = "executions"
    
    id = Column(Integer, primary_key=True, index=True)
    repo_name = Column(String(255), nullable=False, index=True)
    repo_url = Column(String(500), nullable=True)
    branch = Column(String(100), nullable=True)
    commit_hash = Column(String(64), nullable=True)
    error_log = Column(Text, nullable=True)
    error_type = Column(String(100), nullable=True)
    error_message = Column(Text, nullable=True)
    start_time = Column(DateTime, default=datetime.utcnow, nullable=False)
    completion_time = Column(DateTime, nullable=True)
    state = Column(String(50), nullable=False, default="RECEIVED", index=True)
    root_cause = Column(Text, nullable=True)
    root_cause_category = Column(String(100), nullable=True)
    evidence = Column(Text, nullable=True)
    affected_file = Column(String(500), nullable=True)
    affected_line = Column(Integer, nullable=True)
    recommended_fix = Column(Text, nullable=True)
    confidence_estimate = Column(Float, nullable=True)
    patch = Column(Text, nullable=True)
    patch_description = Column(String(255), nullable=True)
    original_test_result = Column(String(50), nullable=True)
    repaired_test_result = Column(String(50), nullable=True)
    regression_detected = Column(Boolean, default=False, nullable=False)
    repair_attempts = Column(Integer, default=0, nullable=False)
    max_repair_attempts = Column(Integer, default=2, nullable=False)
    github_pull_request_url = Column(String(500), nullable=True)
    github_branch_name = Column(String(100), nullable=True)
    security_events_count = Column(Integer, default=0, nullable=False)
    notes = Column(Text, nullable=True)
    
    # Relationships
    events = relationship("ExecutionEvent", back_populates="execution", cascade="all, delete-orphan")
    diagnoses = relationship("Diagnosis", back_populates="execution", cascade="all, delete-orphan")
    patches = relationship("Patch", back_populates="execution", cascade="all, delete-orphan")
    verification_results = relationship("VerificationResult", back_populates="execution", cascade="all, delete-orphan")
    security_events = relationship("SecurityEvent", back_populates="execution", cascade="all, delete-orphan")
    approval_requests = relationship("ApprovalRequest", back_populates="execution", cascade="all, delete-orphan")
    
    __table_args__ = (
        Index('ix_executions_state', 'state'),
        Index('ix_executions_repo_name', 'repo_name'),
    )


class ExecutionEvent(Base):
    """Model representing an event during execution."""
    
    __tablename__ = "execution_events"
    
    id = Column(Integer, primary_key=True, index=True)
    execution_id = Column(Integer, ForeignKey("executions.id", ondelete="CASCADE"), nullable=False)
    timestamp = Column(DateTime, default=datetime.utcnow, nullable=False)
    previous_state = Column(String(50), nullable=False)
    current_state = Column(String(50), nullable=False)
    agent_action = Column(Text, nullable=True)
    tool_invocation = Column(String(200), nullable=True)
    input_reference = Column(String(200), nullable=True)
    output_summary = Column(Text, nullable=True)
    duration_seconds = Column(Float, nullable=True)
    result = Column(String(100), nullable=True)
    security_event = Column(Boolean, default=False, nullable=False)
    
    # Relationships
    execution = relationship("Execution", back_populates="events")
    
    __table_args__ = (
        Index('ix_execution_events_execution', 'execution_id'),
        Index('ix_execution_events_timestamp', 'timestamp'),
    )


class Diagnosis(Base):
    """Model representing a root cause diagnosis."""
    
    __tablename__ = "diagnoses"
    
    id = Column(Integer, primary_key=True, index=True)
    execution_id = Column(Integer, ForeignKey("executions.id", ondelete="CASCADE"), nullable=False)
    error_category = Column(String(100), nullable=True)
    root_cause = Column(Text, nullable=True)
    evidence = Column(Text, nullable=True)
    affected_file = Column(String(500), nullable=True)
    affected_line = Column(Integer, nullable=True)
    explanation = Column(Text, nullable=True)
    recommended_fix = Column(Text, nullable=True)
    confidence_estimate = Column(Float, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    # Relationships
    execution = relationship("Execution", back_populates="diagnoses")
    
    __table_args__ = (
        Index('ix_diagnoses_execution', 'execution_id'),
    )


class Patch(Base):
    """Model representing a code patch."""
    
    __tablename__ = "patches"
    
    id = Column(Integer, primary_key=True, index=True)
    execution_id = Column(Integer, ForeignKey("executions.id", ondelete="CASCADE"), nullable=False)
    patch_text = Column(Text, nullable=False)
    patch_description = Column(String(255), nullable=True)
    original_code = Column(Text, nullable=True)
    modified_code = Column(Text, nullable=True)
    file_path = Column(String(500), nullable=True)
    line_number = Column(Integer, nullable=True)
    is_safe = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    # Relationships
    execution = relationship("Execution", back_populates="patches")
    
    __table_args__ = (
        Index('ix_patches_execution', 'execution_id'),
    )


class VerificationResult(Base):
    """Model representing test verification results."""
    
    __tablename__ = "verification_results"
    
    id = Column(Integer, primary_key=True, index=True)
    execution_id = Column(Integer, ForeignKey("executions.id", ondelete="CASCADE"), nullable=False)
    original_test_exit_code = Column(Integer, nullable=True)
    repaired_test_exit_code = Column(Integer, nullable=True)
    original_test_output = Column(Text, nullable=True)
    repaired_test_output = Column(Text, nullable=True)
    regression_detected = Column(Boolean, default=False, nullable=False)
    test_passed = Column(Boolean, nullable=True)
    execution_duration_seconds = Column(Float, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    # Relationships
    execution = relationship("Execution", back_populates="verification_results")
    
    __table_args__ = (
        Index('ix_verification_results_execution', 'execution_id'),
    )


class SecurityEvent(Base):
    """Model representing a security event."""
    
    __tablename__ = "security_events"
    
    id = Column(Integer, primary_key=True, index=True)
    execution_id = Column(Integer, ForeignKey("executions.id", ondelete="CASCADE"), nullable=True)
    event_type = Column(String(100), nullable=False)
    details = Column(Text, nullable=True)
    raw_input = Column(Text, nullable=True)
    sanitized_input = Column(Text, nullable=True)
    detected_threat = Column(String(200), nullable=True)
    action_taken = Column(String(200), nullable=True)
    timestamp = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    # Relationships
    execution = relationship("Execution", back_populates="security_events")
    
    __table_args__ = (
        Index('ix_security_events_execution', 'execution_id'),
        Index('ix_security_events_timestamp', 'timestamp'),
    )


class ApprovalRequest(Base):
    """Model representing a GitHub approval request."""
    
    __tablename__ = "approval_requests"
    
    id = Column(Integer, primary_key=True, index=True)
    execution_id = Column(Integer, ForeignKey("executions.id", ondelete="CASCADE"), nullable=False)
    github_pr_url = Column(String(500), nullable=True)
    github_pr_number = Column(Integer, nullable=True)
    status = Column(String(50), nullable=False, default="pending")
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    approved_at = Column(DateTime, nullable=True)
    approved_by = Column(String(200), nullable=True)
    rejection_reason = Column(Text, nullable=True)
    
    # Relationships
    execution = relationship("Execution", back_populates="approval_requests")
    
    __table_args__ = (
        Index('ix_approval_requests_execution', 'execution_id'),
        Index('ix_approval_requests_status', 'status'),
    )