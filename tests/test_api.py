"""
MergeMedic AI - API Tests

Tests for the FastAPI backend endpoints.
"""

import json
import pytest
from fastapi.testclient import TestClient


class TestHealth:
    """Health check tests."""

    def test_health_endpoint(self, isolated_db):
        """GET /api/health returns healthy status."""
        client = isolated_db
        response = client.get("/api/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"


class TestDashboard:
    """Dashboard data tests."""

    def test_dashboard_endpoint(self, isolated_db):
        """GET /api/dashboard returns statistics."""
        client = isolated_db
        response = client.get("/api/dashboard")
        assert response.status_code == 200
        data = response.json()
        # Should have statistics fields
        assert "total_executions" in data
        assert "verified_repairs" in data


class TestExecutions:
    """Execution management tests."""

    def test_list_executions_empty(self, isolated_db):
        """GET /api/executions returns empty list when no executions."""
        client = isolated_db
        response = client.get("/api/executions?limit=50")
        assert response.status_code == 200
        data = response.json()
        assert "executions" in data
        assert data["total"] == 0


class TestTrapPack:
    """Trap pack tests."""

    def test_trap_pack_results(self, isolated_db):
        """GET /api/trap-pack/results returns results."""
        client = isolated_db
        response = client.get("/api/trap-pack/results")
        assert response.status_code == 200
        data = response.json()
        assert "results" in data


class TestFrontend:
    """Frontend serving tests."""

    def test_root_returns_html(self, isolated_db):
        """GET / returns HTTP 200 and actual dashboard HTML."""
        client = isolated_db
        response = client.get("/")
        assert response.status_code == 200
        html = response.text
        assert "<!DOCTYPE html>" in html
        assert "MergeMedic" in html