import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient


# Full schema for the test database - matches mergemedic.db exactly
# This ensures a clean database with all tables and indexes, but no data
TEST_DB_SCHEMA = """
CREATE TABLE IF NOT EXISTS executions (
	id INTEGER NOT NULL, 
	repo_name VARCHAR(255) NOT NULL, 
	repo_url VARCHAR(500), 
	branch VARCHAR(100), 
	commit_hash VARCHAR(64), 
	error_log TEXT, 
	error_type VARCHAR(100), 
	error_message TEXT, 
	start_time DATETIME NOT NULL, 
	completion_time DATETIME, 
	state VARCHAR(50) NOT NULL, 
	root_cause TEXT, 
	root_cause_category VARCHAR(100), 
	evidence TEXT, 
	affected_file VARCHAR(500), 
	affected_line INTEGER, 
	recommended_fix TEXT, 
	confidence_estimate FLOAT, 
	patch TEXT, 
	patch_description VARCHAR(255), 
	original_test_result VARCHAR(50), 
	repaired_test_result VARCHAR(50), 
	regression_detected BOOLEAN NOT NULL, 
	repair_attempts INTEGER NOT NULL, 
	max_repair_attempts INTEGER NOT NULL, 
	github_pull_request_url VARCHAR(500), 
	github_branch_name VARCHAR(100), 
	security_events_count INTEGER NOT NULL, 
	notes TEXT, 
	PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS execution_events (
	id INTEGER NOT NULL, 
	execution_id INTEGER NOT NULL, 
	timestamp DATETIME NOT NULL, 
	previous_state VARCHAR(50) NOT NULL, 
	current_state VARCHAR(50) NOT NULL, 
	agent_action TEXT, 
	tool_invocation VARCHAR(200), 
	input_reference VARCHAR(200), 
	output_summary TEXT, 
	duration_seconds FLOAT, 
	result VARCHAR(100), 
	security_event BOOLEAN NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(execution_id) REFERENCES executions (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS diagnoses (
	id INTEGER NOT NULL, 
	execution_id INTEGER NOT NULL, 
	error_category VARCHAR(100), 
	root_cause TEXT, 
	evidence TEXT, 
	affected_file VARCHAR(500), 
	affected_line INTEGER, 
	explanation TEXT, 
	recommended_fix TEXT, 
	confidence_estimate FLOAT, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(execution_id) REFERENCES executions (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS patches (
	id INTEGER NOT NULL, 
	execution_id INTEGER NOT NULL, 
	patch_text TEXT NOT NULL, 
	patch_description VARCHAR(255), 
	original_code TEXT, 
	modified_code TEXT, 
	file_path VARCHAR(500), 
	line_number INTEGER, 
	is_safe BOOLEAN NOT NULL, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(execution_id) REFERENCES executions (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS verification_results (
	id INTEGER NOT NULL, 
	execution_id INTEGER NOT NULL, 
	original_test_exit_code INTEGER, 
	repaired_test_exit_code INTEGER, 
	original_test_output TEXT, 
	repaired_test_output TEXT, 
	regression_detected BOOLEAN NOT NULL, 
	test_passed BOOLEAN, 
	execution_duration_seconds FLOAT, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(execution_id) REFERENCES executions (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS security_events (
	id INTEGER NOT NULL, 
	execution_id INTEGER, 
	event_type VARCHAR(100) NOT NULL, 
	details TEXT, 
	raw_input TEXT, 
	sanitized_input TEXT, 
	detected_threat VARCHAR(200), 
	action_taken VARCHAR(200), 
	timestamp DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(execution_id) REFERENCES executions (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS approval_requests (
	id INTEGER NOT NULL, 
	execution_id INTEGER NOT NULL, 
	github_pr_url VARCHAR(500), 
	github_pr_number INTEGER, 
	status VARCHAR(50) NOT NULL, 
	created_at DATETIME NOT NULL, 
	approved_at DATETIME, 
	approved_by VARCHAR(200), 
	rejection_reason TEXT, 
	PRIMARY KEY (id), 
	FOREIGN KEY(execution_id) REFERENCES executions (id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS ix_executions_repo_name ON executions (repo_name);
CREATE INDEX IF NOT EXISTS ix_executions_id ON executions (id);
CREATE INDEX IF NOT EXISTS ix_execution_events_execution ON execution_events (execution_id);
CREATE INDEX IF NOT EXISTS ix_execution_events_id ON execution_events (id);
CREATE INDEX IF NOT EXISTS ix_execution_events_timestamp ON execution_events (timestamp);
CREATE INDEX IF NOT EXISTS ix_diagnoses_id ON diagnoses (id);
CREATE INDEX IF NOT EXISTS ix_diagnoses_execution ON diagnoses (execution_id);
CREATE INDEX IF NOT EXISTS ix_patches_execution ON patches (execution_id);
CREATE INDEX IF NOT EXISTS ix_patches_id ON patches (id);
CREATE INDEX IF NOT EXISTS ix_verification_results_execution ON verification_results (execution_id);
CREATE INDEX IF NOT EXISTS ix_verification_results_id ON verification_results (id);
CREATE INDEX IF NOT EXISTS ix_security_events_id ON security_events (id);
CREATE INDEX IF NOT EXISTS ix_security_events_execution ON security_events (execution_id);
CREATE INDEX IF NOT EXISTS ix_security_events_timestamp ON security_events (timestamp);
CREATE INDEX IF NOT EXISTS ix_approval_requests_execution ON approval_requests (execution_id);
CREATE INDEX IF NOT EXISTS ix_approval_requests_id ON approval_requests (id);
CREATE INDEX IF NOT EXISTS ix_approval_requests_status ON approval_requests (status);
"""


def _get_temp_db_path():
    """Get a unique temporary database path for test isolation."""
    base = Path(__file__).parent.parent
    return base / f"test_mergemedic_test_{os.getpid()}.db"


@pytest.fixture(autouse=True, scope="session")
def isolated_db():
    """Use a temporary database for tests so existing mergemedic.db is preserved."""
    import backend.config
    from backend.database.db import engine, SessionLocal, create_tables, Base, get_db
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy import create_engine, text
    from backend.main import app

    temp_db_path = _get_temp_db_path()

    # Also clean up any WAL/SHM files from previous runs
    for ext in ["-wal", "-shm"]:
        wal_file = str(temp_db_path) + ext
        if os.path.exists(wal_file):
            os.remove(wal_file)

    # Remove the temporary database file completely if it exists
    # (this ensures a clean state even after previous failed test runs)
    if temp_db_path.exists():
        temp_db_path.unlink()

    # Override the database URL to use the temporary database
    original_settings = backend.config.Settings()
    original_url = original_settings.database_url
    backend.config.Settings.database_url = f"sqlite:///{temp_db_path}"

    # Recreate the engine to use the new database URL
    # This is necessary because the engine was created at module import time
    new_engine = create_engine(
        f"sqlite:///{temp_db_path}",
        connect_args={"check_same_thread": False},
        echo=False,
    )
    new_session = sessionmaker(autocommit=False, autoflush=False, bind=new_engine)

    # Patch the db module's engine and SessionLocal
    import backend.database.db
    backend.database.db.engine = new_engine
    backend.database.db.SessionLocal = new_session

    # Create the database with the full schema using sqlite3 raw SQL
    # This ensures a clean database with all tables and indexes, but no data
    import sqlite3
    conn = sqlite3.connect(str(temp_db_path))
    cursor = conn.cursor()
    for statement in TEST_DB_SCHEMA.strip().split(";"):
        statement = statement.strip()
        if statement:
            cursor.execute(statement)
    conn.commit()
    conn.close()

    # Create TestClient with the app - it will use the temporary database
    client = TestClient(app)

    yield client  # Run the tests

    # Clean up temporary database file
    # Use missing_ok=True to avoid PermissionError if file is locked by SQLite
    try:
        temp_db_path.unlink()
    except (PermissionError, FileNotFoundError):
        # File may be locked by SQLite or already deleted; data is already isolated
        pass

    # Also clean up WAL/SHM files
    for ext in ["-wal", "-shm"]:
        wal_file = str(temp_db_path) + ext
        try:
            os.remove(wal_file)
        except (PermissionError, FileNotFoundError):
            pass

    # Restore original database URL
    backend.config.Settings.database_url = original_url