"""
MergeMedic AI - Log Analysis Agent

Analyzes real Python errors and tracebacks.

Support: SyntaxError, NameError, TypeError, AttributeError,
ImportError, ModuleNotFoundError, IndexError, KeyError,
ZeroDivisionError, AssertionError, FileNotFoundError

Extracts:
- Exception type
- Error message
- File path
- Line number
- Function name
- Relevant traceback
- Probable affected code

Identifies the most relevant failure rather than simply displaying
the entire log.

Provides structured results.
"""

import json
from typing import Any, Dict, Optional

from backend.agents.failure_detector import FailureDetector, FailureInfo


class LogAnalysisResult:
    """Result of log analysis."""
    
    def __init__(self):
        self.detector = FailureDetector()
        self.failure_info: FailureInfo = FailureInfo()
        self.most_relevant: Optional[Dict[str, Any]] = None
        self.structured_output: Optional[Dict[str, Any]] = None
    
    def analyze(self, error_log: str) -> Dict[str, Any]:
        """
        Analyze an error log and return structured results.
        
        Args:
            error_log: Raw error log or traceback text
            
        Returns:
            Dictionary with analysis results
        """
        # Detect and extract failure information
        self.failure_info = self.detector.detect(error_log)
        
        # Identify the most relevant failure
        self.most_relevant = self.detector.identify_most_relevant_failure(self.failure_info)
        
        # Build structured output
        self.structured_output = self._build_structured_output()
        
        return self.structured_output
    
    def _build_structured_output(self) -> Dict[str, Any]:
        """Build the structured analysis output."""
        base = {
            "exception_type": self.failure_info.exception_type,
            "error_message": self.failure_info.error_message,
            "file_path": self.failure_info.file_path,
            "line_number": self.failure_info.line_number,
            "function_name": self.failure_info.function_name,
            "traceback": self.failure_info.traceback,
            "relevant_code": self.failure_info.relevant_code,
            "most_relevant_failure": self.most_relevant,
        }
        
        # Add any additional traceback text if available
        if self.failure_info.traceback:
            base["raw_traceback_snippet"] = self.failure_info.traceback[:500]
        
        return base
    
    def get_failure_summary(self) -> str:
        """Get a human-readable summary of the analysis."""
        if not self.failure_info.exception_type:
            return "No detectable failure found in the provided log."
        
        summary_parts = [
            f"Exception Type: {self.failure_info.exception_type}",
        ]
        
        if self.failure_info.error_message:
            summary_parts.append(f"Message: {self.failure_info.error_message}")
        
        if self.failure_info.file_path:
            summary_parts.append(f"File: {self.failure_info.file_path}")
        
        if self.failure_info.line_number:
            summary_parts.append(f"Line: {self.failure_info.line_number}")
        
        if self.failure_info.function_name:
            summary_parts.append(f"Function: {self.failure_info.function_name}")
        
        return " | ".join(summary_parts)


class SyntaxErrorAnalyzer:
    """Specialized analyzer for SyntaxError patterns."""
    
    def analyze(self, error_log: str) -> Dict[str, Any]:
        """Analyze SyntaxError specifically."""
        result = {"error_type": "SyntaxError", "analysis": "syntax_analysis"}
        
        # Check for common syntax patterns
        if "invalid syntax" in error_log.lower():
            result["specific_issue"] = "Invalid Python syntax detected"
        if "indentation" in error_log.lower():
            result["specific_issue"] = "Indentation error detected"
        if "missing parentheses" in error_log.lower() or "unexpected EOF" in error_log.lower():
            result["specific_issue"] = "Missing parentheses or unbalanced syntax"
        
        return result


class NameErrorAnalyzer:
    """Specialized analyzer for NameError patterns."""
    
    def analyze(self, error_log: str) -> Dict[str, Any]:
        """Analyze NameError specifically."""
        result = {"error_type": "NameError", "analysis": "name_analysis"}
        
        if "is not defined" in error_log.lower():
            result["specific_issue"] = "Variable or name is not defined"
        if "global name" in error_log.lower():
            result["specific_issue"] = "Global name not found"
        
        return result