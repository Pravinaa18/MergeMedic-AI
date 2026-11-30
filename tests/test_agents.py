"""
MergeMedic AI - Agent Tests

Tests for the core agent modules.
"""

import json
import pytest
from backend.agents.failure_detector import FailureDetector
from backend.agents.log_analyzer import LogAnalysisResult
from backend.agents.diagnosis_agent import RootCauseDiagnosis, DiagnosisAgent
from backend.providers.mock_provider import MockProvider


class TestFailureDetector:
    """Tests for the failure detection agent."""

    def setup_method(self):
        self.detector = FailureDetector()

    def test_detect_syntax_error(self):
        """Detect SyntaxError from log."""
        log = "SyntaxError: invalid syntax\nFile 'test.py', line 5, in module"
        info = self.detector.detect(log)
        assert info.exception_type == "SyntaxError"

    def test_detect_name_error(self):
        """Detect NameError from log."""
        log = "NameError: name 'undefined_var' is not defined"
        info = self.detector.detect(log)
        assert info.exception_type == "NameError"

    def test_detect_type_error(self):
        """Detect TypeError from log."""
        log = "TypeError: unsupported operand(s) for +: 'int' and 'str'"
        info = self.detector.detect(log)
        assert info.exception_type == "TypeError"

    def test_identify_most_relevant(self):
        """Identify the most relevant failure."""
        info = FailureInfo if hasattr(self.detector, 'FailureInfo') else object()
        # Create failure info manually
        from backend.agents.failure_detector import FailureInfo
        info = FailureInfo()
        info.exception_type = "NameError"
        info.error_message = "name 'x' is not defined"
        info.file_path = "test.py"
        info.line_number = 5
        
        result = self.detector.identify_most_relevant_failure(info)
        assert result["primary_failure"] == "NameError"
        assert result["confidence"] > 0


class TestLogAnalyzer:
    """Tests for the log analysis agent."""

    def setup_method(self):
        self.analyzer = LogAnalysisResult()

    def test_analyze_name_error(self):
        """Analyze NameError log."""
        log = "NameError: name 'undefined_var' is not defined\nFile 'test.py', line 5, in func"
        result = self.analyzer.analyze(log)
        assert result["exception_type"] == "NameError"

    def test_analyze_syntax_error(self):
        """Analyze SyntaxError log."""
        log = "SyntaxError: invalid syntax\nFile 'test.py', line 5"
        result = self.analyzer.analyze(log)
        assert result["exception_type"] == "SyntaxError"


class TestDiagnosisAgent:
    """Tests for the root cause diagnosis agent."""

    def setup_method(self):
        self.ai_provider = MockProvider()
        self.diagnosis_agent = DiagnosisAgent(ai_provider=self.ai_provider)

    def test_diagnose_name_error(self):
        """Diagnose a NameError."""
        error_log = "NameError: name 'undefined_var' is not defined"
        source_code = "def calculate_average(marks):\n    return sum(marks) / len(mark)\n"
        
        diagnosis = self.diagnosis_agent.diagnose(error_log, source_code, "calculator.py")
        
        assert diagnosis.error_category == "NameError"
        assert diagnosis.affected_line is not None
        assert diagnosis.confidence_estimate > 0
        assert diagnosis.recommended_fix is not None

    def test_diagnose_syntax_error(self):
        """Diagnose a SyntaxError."""
        error_log = "SyntaxError: invalid syntax"
        source_code = "def calc():\n    return sum / 2\n"
        
        diagnosis = self.diagnosis_agent.diagnose(error_log, source_code, "calculator.py")
        
        assert diagnosis.error_category == "SyntaxError"
        assert diagnosis.recommended_fix is not None

    def test_diagnosis_has_evidence(self):
        """Diagnosis should have evidence items."""
        error_log = "NameError: name 'x' is not defined"
        source_code = "def func():\n    return x\n"
        
        diagnosis = self.diagnosis_agent.diagnose(error_log, source_code, "calculator.py")
        
        assert len(diagnosis.evidence) > 0
        # Should have exception type evidence
        exception_evidence = [e for e in diagnosis.evidence if e["type"] == "exception_type_detected"]
        assert len(exception_evidence) > 0


class TestMockProvider:
    """Tests for the mock AI provider."""

    def test_generate_returns_string(self):
        """Mock provider generates string response."""
        provider = MockProvider()
        result = provider.generate("Test prompt")
        assert isinstance(result, str)

    def test_generate_structured_returns_dict(self):
        """Mock provider generates structured response."""
        provider = MockProvider()
        schema = {"type": "str", "message": "str", "confidence": "float"}
        result = provider.generate_structured("Test prompt", schema)
        assert isinstance(result, dict)