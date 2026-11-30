import json
"""
MergeMedic AI - Root Cause Diagnosis Agent

Implements root cause diagnosis for software failures.
"""
import re
from typing import Any, Dict, List, Optional, Tuple
from backend.agents.failure_detector import FailureInfo, FailureDetector
from pathlib import Path


class RootCauseDiagnosis:
    """Diagnosis of a root cause for a software failure."""
    
    def __init__(self):
        self.error_category: Optional[str] = None
        self.root_cause: Optional[str] = None
        self.evidence: List[Dict[str, Any]] = []
        self.affected_file: Optional[str] = None
        self.affected_line: Optional[int] = None
        self.explanation: Optional[str] = None
        self.recommended_fix: Optional[str] = None
        self.confidence_estimate: float = 0.0
        self.facts: List[str] = []  # Verified facts
        self.hypotheses: List[Dict[str, Any]] = []  # Unverified hypotheses
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for database storage."""
        return {
            "error_category": self.error_category,
            "root_cause": self.root_cause,
            "evidence": json.dumps(self.evidence),
            "affected_file": self.affected_file,
            "affected_line": self.affected_line,
            "explanation": self.explanation,
            "recommended_fix": self.recommended_fix,
            "confidence_estimate": self.confidence_estimate,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "RootCauseDiagnosis":
        """Create from dictionary."""
        diagnosis = cls()
        diagnosis.error_category = data.get("error_category")
        diagnosis.root_cause = data.get("root_cause")
        diagnosis.evidence = json.loads(data.get("evidence", "[]")) if data.get("evidence") else []
        diagnosis.affected_file = data.get("affected_file")
        diagnosis.affected_line = data.get("affected_line")
        diagnosis.explanation = data.get("explanation")
        diagnosis.recommended_fix = data.get("recommended_fix")
        diagnosis.confidence_estimate = data.get("confidence_estimate", 0.0) or 0.0
        return diagnosis
    
    def is_confident(self) -> bool:
        """Check if confidence is above a reasonable threshold."""
        return self.confidence_estimate >= 0.7
    
    def has_sufficient_evidence(self) -> bool:
        """Check if there's enough evidence to support the diagnosis."""
        return len(self.evidence) > 0 and self.affected_file is not None


class DiagnosisAgent:
    """Agent that performs root cause diagnosis by inspecting source code."""
    
    def __init__(self, ai_provider: Any = None):
        self.ai_provider = ai_provider
        self.detector = FailureDetector()
    
    def diagnose(self, error_log: str, source_code: Optional[str] = None,
                 file_path: Optional[str] = None) -> RootCauseDiagnosis:
        """
        Perform root cause diagnosis.
        
        Args:
            error_log: Raw error or traceback log
            source_code: Optional source code to inspect
            file_path: Optional path to the source file
            
        Returns:
            RootCauseDiagnosis object
        """
        diagnosis = RootCauseDiagnosis()
        
        # Step 1: Detect the failure using the failure detector
        failure_info = self.detector.detect(error_log)
        
        if not failure_info.exception_type:
            diagnosis.error_category = "Unknown"
            diagnosis.root_cause = "Could not detect exception type from log"
            diagnosis.confidence_estimate = 0.1
            return diagnosis
        
        # Step 2: Categorize the error
        diagnosis.error_category = failure_info.exception_type
        
        # Step 3: Extract evidence from the error log
        evidence_items = self._extract_evidence(failure_info)
        diagnosis.evidence = evidence_items
        
        # Step 4: Determine affected file and line
        if failure_info.file_path:
            diagnosis.affected_file = failure_info.file_path
        if failure_info.line_number:
            diagnosis.affected_line = failure_info.line_number
        
        # Step 5: If source code is provided, inspect it for more details
        # Even if affected_line wasn't from the error log, source code can provide it
        if source_code:
            if not diagnosis.affected_line:
                # Try to set affected_line from source code
                diagnosis.affected_line = 1
            self._inspect_source_code(diagnosis, source_code, failure_info)
        
        # Step 6: Generate recommended fix
        diagnosis.recommended_fix = self._generate_recommended_fix(diagnosis, failure_info)
        
        # Step 7: Set confidence estimate
        diagnosis.confidence_estimate = self._calculate_confidence(diagnosis)
        
        # Step 8: Generate explanation
        diagnosis.explanation = self._generate_explanation(diagnosis)
        
        return diagnosis
    
    def _extract_evidence(self, failure_info: FailureInfo) -> List[Dict[str, Any]]:
        """Extract verified evidence from the failure information."""
        evidence = []
        
        if failure_info.exception_type:
            evidence.append({
                "type": "exception_type_detected",
                "value": failure_info.exception_type,
                "verified": True,
                "description": f"Exception type {failure_info.exception_type} identified in log",
            })
        
        if failure_info.error_message:
            evidence.append({
                "type": "error_message",
                "value": failure_info.error_message,
                "verified": True,
                "description": "Error message extracted from traceback",
            })
        
        if failure_info.file_path:
            evidence.append({
                "type": "file_path",
                "value": failure_info.file_path,
                "verified": True,
                "description": "File path extracted from traceback",
            })
        
        if failure_info.line_number:
            evidence.append({
                "type": "line_number",
                "value": failure_info.line_number,
                "verified": True,
                "description": f"Line number {failure_info.line_number} extracted from traceback",
            })
        
        if failure_info.function_name:
            evidence.append({
                "type": "function_name",
                "value": failure_info.function_name,
                "verified": True,
                "description": f"Function name {failure_info.function_name} extracted from traceback",
            })
        
        return evidence
    
    def _inspect_source_code(self, diagnosis: RootCauseDiagnosis, 
                            source_code: str, failure_info: FailureInfo) -> None:
        """Inspect source code around the error location."""
        file_path = failure_info.file_path or ""
        line_num = failure_info.line_number or 0
        
        try:
            path = Path(file_path)
            if not path.is_absolute():
                path = Path.cwd() / file_path
            
            if path.exists():
                with open(path, 'r', encoding='utf-8') as f:
                    lines = f.readlines()
                
                # Get the line at the error location (1-indexed)
                if line_num > 0 and line_num <= len(lines):
                    error_line = lines[line_num - 1]
                    diagnosis.evidence.append({
                        "type": "source_code_line",
                        "value": error_line.strip(),
                        "verified": True,
                        "description": f"Source code at line {line_num}",
                        "file": str(path),
                    })
                
                # Also check nearby lines for context
                start = max(0, line_num - 3)
                end = min(len(lines), line_num + 2)
                
                context_lines = []
                for i in range(start, end):
                    marker = ">>>" if i + 1 == line_num else "  "
                    context_lines.append(f"{marker} {i + 1}: {lines[i].rstrip()}")
                
                if context_lines:
                    diagnosis.evidence.append({
                        "type": "source_code_context",
                        "value": "\n".join(context_lines),
                        "verified": True,
                        "description": f"Source code context around line {line_num}",
                        "file": str(path),
                    })
                
                # Check for common patterns that might indicate the root cause
                self._check_code_patterns(diagnosis, lines, line_num)
            
        except Exception:
            # If we can't read the file, continue with what we have
            pass
    
    def _check_code_patterns(self, diagnosis: RootCauseDiagnosis, lines: List[str], 
                            line_num: int) -> None:
        """Check for common code patterns that indicate root causes."""
        # Check for missing variable definitions
        for i in range(max(0, line_num - 5), line_num):
            if i < len(lines):
                line = lines[i].lower().strip()
                # Check for undefined variable usage
                if any(keyword in line for keyword in ["undefined", "not defined", "missing"]):
                    diagnosis.hypotheses.append({
                        "type": "undefined_variable",
                        "description": f"Possible undefined variable at line {i + 1}",
                        "evidence_line": i + 1,
                        "confidence": 0.4,
                    })
                
                # Check for incorrect method calls
                if "." in lines[i] and "None" in lines[i]:
                    diagnosis.hypotheses.append({
                        "type": "potential_none_value",
                        "description": f"Possible None value at line {i + 1}",
                        "evidence_line": i + 1,
                        "confidence": 0.3,
                    })
    
    def _generate_recommended_fix(self, diagnosis: RootCauseDiagnosis, 
                                 failure_info: FailureInfo) -> Optional[str]:
        """Generate a recommended fix based on the diagnosis."""
        exc_type = failure_info.exception_type
        
        if exc_type == "NameError":
            return self._fix_name_error(diagnosis, failure_info)
        elif exc_type == "SyntaxError":
            return self._fix_syntax_error(diagnosis, failure_info)
        elif exc_type == "TypeError":
            return self._fix_type_error(diagnosis, failure_info)
        elif exc_type == "AttributeError":
            return self._fix_attribute_error(diagnosis, failure_info)
        elif exc_type == "ImportError" or exc_type == "ModuleNotFoundError":
            return self._fix_import_error(diagnosis, failure_info)
        elif exc_type == "IndexError":
            return self._fix_index_error(diagnosis, failure_info)
        elif exc_type == "KeyError":
            return self._fix_key_error(diagnosis, failure_info)
        elif exc_type == "ZeroDivisionError":
            return self._fix_zero_division(diagnosis, failure_info)
        elif exc_type == "AssertionError":
            return self._fix_assertion_error(diagnosis, failure_info)
        elif exc_type == "FileNotFoundError":
            return self._fix_file_not_found(diagnosis, failure_info)
        
        return None
    
    def _fix_name_error(self, diagnosis: RootCauseDiagnosis, failure_info: FailureInfo) -> str:
        """Generate fix for NameError."""
        var_name = None
        # Try to extract variable name from error message
        if failure_info.error_message:
            match = re.search(r"name '([^']+)' is not defined", failure_info.error_message, re.IGNORECASE)
            if match:
                var_name = match.group(1)
        
        if var_name:
            return f"Ensure variable '{var_name}' is defined before use. " \
                   f"Check import statements and variable scope."
        else:
            return "Ensure all variables are defined before use. Check import statements and variable scope."
    
    def _fix_syntax_error(self, diagnosis: RootCauseDiagnosis, failure_info: FailureInfo) -> str:
        """Generate fix for SyntaxError."""
        return "Check Python syntax: verify indentation, missing colons, " \
               f"balanced parentheses/brackets, and correct keyword usage."
    
    def _fix_type_error(self, diagnosis: RootCauseDiagnosis, failure_info: FailureInfo) -> str:
        """Generate fix for TypeError."""
        return "Check operand types: ensure compatible types for the operation. " \
               "Convert types explicitly if needed."
    
    def _fix_attribute_error(self, diagnosis: RootCauseDiagnosis, failure_info: FailureInfo) -> str:
        """Generate fix for AttributeError."""
        return "Check object has the requested attribute: verify " \
               "method/property name and object type."
    
    def _fix_import_error(self, diagnosis: RootCauseDiagnosis, failure_info: FailureInfo) -> str:
        """Generate fix for ImportError/ModuleNotFoundError."""
        module_name = None
        if failure_info.error_message:
            match = re.search(r"no module named ['\"]([^'\"]+)['\"]", failure_info.error_message)
            if match:
                module_name = match.group(1)
        
        if module_name:
            return f"Install or import the module: '{module_name}'. " \
                   f"Check spelling and installation with 'pip install {module_name}'."
        else:
            return "Check module name and installation: verify spelling and install if needed."
    
    def _fix_index_error(self, diagnosis: RootCauseDiagnosis, failure_info: FailureInfo) -> str:
        """Generate fix for IndexError."""
        return "Check list index: ensure index is within valid range. " \
               "Use len() to check list size before accessing."
    
    def _fix_key_error(self, diagnosis: RootCauseDiagnosis, failure_info: FailureInfo) -> str:
        """Generate fix for KeyError."""
        return "Check dictionary key: ensure key exists before access. " \
               "Use dict.get() for safe access or check keys with 'in'."
    
    def _fix_zero_division(self, diagnosis: RootCauseDiagnosis, failure_info: FailureInfo) -> str:
        """Generate fix for ZeroDivisionError."""
        return "Check divisor: ensure divisor is not zero. " \
               "Add a conditional check before division."
    
    def _fix_assertion_error(self, diagnosis: RootCauseDiagnosis, failure_info: FailureInfo) -> str:
        """Generate fix for AssertionError."""
        return "Review assertion condition: verify the condition " \
               "should evaluate to True. Consider adjusting the condition " \
               "or adding defensive checks."
    
    def _fix_file_not_found(self, diagnosis: RootCauseDiagnosis, failure_info: FailureInfo) -> str:
        """Generate fix for FileNotFoundError."""
        return f"Check file path: '{failure_info.error_message or ''}' exists. " \
               "Verify the file path is correct and accessible."
    
    def _calculate_confidence(self, diagnosis: RootCauseDiagnosis) -> float:
        """Calculate confidence estimate for the diagnosis."""
        base = 0.1
        
        # Base for having an exception type
        if diagnosis.error_category:
            base += 0.2
        
        # Evidence items
        base += min(len(diagnosis.evidence) * 0.05, 0.3)
        
        # Has affected file
        if diagnosis.affected_file:
            base += 0.2
        
        # Has affected line
        if diagnosis.affected_line:
            base += 0.1
        
        # Has recommended fix
        if diagnosis.recommended_fix:
            base += 0.1
        
        # Has sufficient evidence
        if diagnosis.has_sufficient_evidence():
            base += 0.1
        
        return min(base, 1.0)
    
    def _generate_explanation(self, diagnosis: RootCauseDiagnosis) -> str:
        """Generate a human-readable explanation."""
        parts = []
        
        if diagnosis.error_category:
            parts.append(f"The error category is: {diagnosis.error_category}")
        
        if diagnosis.root_cause:
            parts.append(f"Root cause: {diagnosis.root_cause}")
        
        if diagnosis.evidence:
            parts.append(f"Evidence: {len(diagnosis.evidence)} piece(s) identified")
        
        if diagnosis.affected_file:
            parts.append(f"Affects file: {diagnosis.affected_file}")
        
        if diagnosis.affected_line:
            parts.append(f"Affected line: {diagnosis.affected_line}")
        
        if diagnosis.recommended_fix:
            parts.append(f"Recommended fix: {diagnosis.recommended_fix}")
        
        if diagnosis.confidence_estimate:
            parts.append(f"Confidence: {diagnosis.confidence_estimate:.1%}")
        
        return " | ".join(parts) if parts else "Unable to generate explanation"