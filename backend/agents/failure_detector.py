"""
MergeMedic AI - Failure Detection Agent

Detects and categorizes software failures from error logs, CI outputs,
and test reports. Supports Python exception types as specified in the
requirements.

Identifies:
- Exception type
- Error message
- File path
- Line number
- Function name
- Relevant traceback
- Most relevant failure (not just displaying entire log)
"""

import re
import json
from typing import Any, Dict, List, Optional, Tuple
from pathlib import Path


class FailureInfo:
    """Structured failure information extracted from logs."""
    
    def __init__(self):
        self.exception_type: Optional[str] = None
        self.error_message: Optional[str] = None
        self.file_path: Optional[str] = None
        self.line_number: Optional[int] = None
        self.function_name: Optional[str] = None
        self.traceback: Optional[str] = None
        self.relevant_code: Optional[str] = None
        self.all_exception_types: List[str] = []
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "exception_type": self.exception_type,
            "error_message": self.error_message,
            "file_path": self.file_path,
            "line_number": self.line_number,
            "function_name": self.function_name,
            "traceback": self.traceback,
            "relevant_code": self.relevant_code,
        }


class FailureDetector:
    """Detects and categorizes software failures from error logs."""
    
    # Patterns for extracting Python traceback information
    TRACEBACK_PATTERNS = [
        # Standard Python traceback format
        r'(\w+Error|ValueError|TypeError|NameError|SyntaxError|KeyError|IndexError|'
        r'AttributeError|ImportError|ModuleNotFoundError|ZeroDivisionError|AssertionError)'
        r':\s*(.+)',
        r'File "([^"]+)", line (\d+), in (\w+)',
        r'at (\w+)\.([\w<>\[\]]+)\(([^)]*)\)',
    ]
    
    # Known Python exception patterns
    EXCEPTION_PATTERNS = {
        "SyntaxError": r"SyntaxError\((.*)\)",
        "NameError": r"NameError\((.*)\)",
        "TypeError": r"TypeError\((.*)\)",
        "AttributeError": r"AttributeError\((.*)\)",
        "ImportError": r"ImportError\((.*)\)",
        "ModuleNotFoundError": r"ModuleNotFoundError\((.*)\)",
        "IndexError": r"IndexError\((.*)\)",
        "KeyError": r"KeyError\((.*)\)",
        "ZeroDivisionError": r"ZeroDivisionError\((.*)\)",
        "AssertionError": r"AssertionError\((.*)\)",
        "FileNotFoundError": r"FileNotFoundError\((.*)\)",
    }
    
    # Supported exception types per requirements
    SUPPORTED_TYPES = [
        "SyntaxError", "NameError", "TypeError", "AttributeError",
        "ImportError", "ModuleNotFoundError", "IndexError", "KeyError",
        "ZeroDivisionError", "AssertionError", "FileNotFoundError"
    ]
    
    def detect(self, error_log: str) -> FailureInfo:
        """
        Detect and extract failure information from an error log.
        
        Returns a FailureInfo object with extracted data.
        """
        info = FailureInfo()
        
        if not error_log or not error_log.strip():
            return info
        
        # Normalize the log
        log = error_log.strip()
        
        # Extract exception type
        exc_type = self._extract_exception_type(log)
        if exc_type:
            info.exception_type = exc_type
            info.all_exception_types.append(exc_type)
        
        # Extract error message
        info.error_message = self._extract_error_message(log)
        
        # Extract file path, line number, function name from traceback
        self._extract_traceback_info(log, info)
        
        # Extract relevant code surrounding the error
        info.relevant_code = self._extract_relevant_code(log, info)
        
        return info
    
    def _extract_exception_type(self, log: str) -> Optional[str]:
        """Extract the exception type from the error log."""
        # Look for exception type at the start of a line
        patterns = [
            r'^(\w+Error):',  # At start of line
            r'\b(\w+Error):\s',  # After newline
        ]
        
        for pattern in patterns:
            match = re.search(pattern, log, re.MULTILINE | re.IGNORECASE)
            if match:
                exc_type = match.group(1)
                if exc_type in self.SUPPORTED_TYPES:
                    return exc_type
        
        # Check for exception types anywhere in the log
        for exc in self.SUPPORTED_TYPES:
            if re.search(r'\b' + re.escape(exc) + r'\b', log, re.IGNORECASE):
                # Verify it's not just part of a word
                if re.search(r'(?<!\w)' + re.escape(exc) + r'(?!\w)', log, re.IGNORECASE):
                    return exc
        
        return None
    
    def _extract_error_message(self, log: str) -> Optional[str]:
        """Extract the error message from the error log."""
        # Try to find the message after the exception type
        match = re.search(r'(?:SyntaxError|NameError|TypeError|AttributeError|'
                          r'ImportError|ModuleNotFoundError|IndexError|KeyError|'
                          r'ZeroDivisionError|AssertionError|FileNotFoundError)\s*:\s*(.+)', 
                          log, re.IGNORECASE)
        if match:
            return match.group(1).strip()
        
        # Fallback: extract text after "Error:" 
        match = re.search(r'Error\s*:\s*(.+)', log)
        if match:
            return match.group(1).strip()
        
        return None
    
    def _extract_traceback_info(self, log: str, info: FailureInfo) -> None:
        """Extract file path, line number, and function name from traceback."""
        # Pattern: File "path", line number, in function_name
        match = re.search(r'File "([^"]+)", line (\d+), in (\w+)', log)
        if match:
            info.file_path = match.group(1)
            info.line_number = int(match.group(2))
            info.function_name = match.group(3)
        
        # Alternative: just "line number, in function_name" without "File"
        if not info.file_path:
            match = re.search(r'line (\d+), in (\w+)', log)
            if match:
                info.line_number = int(match.group(1))
                info.function_name = match.group(2)
    
    def _extract_relevant_code(self, log: str, info: FailureInfo) -> Optional[str]:
        """Extract the most relevant code snippet related to the error."""
        if not info.line_number or not info.file_path:
            return None
        
        try:
            file_path = Path(info.file_path)
            if not file_path.is_absolute():
                # Try relative to current directory
                file_path = Path.cwd() / info.file_path
            
            if file_path.exists():
                with open(file_path, 'r', encoding='utf-8') as f:
                    lines = f.readlines()
                
                line_num = info.line_number
                # Get surrounding code (3 lines before and after)
                start = max(0, line_num - 4)
                end = min(len(lines), line_num + 2)  # +2 because line_num is 1-indexed, end is exclusive
                
                # Build code snippet
                snippet_lines = []
                for i in range(start, end):
                    marker = ">>>" if i + 1 == line_num else "  "
                    snippet_lines.append(f"{marker} {i + 1}: {lines[i].rstrip()}")
                
                return "\n".join(snippet_lines)
        except Exception:
            pass
        
        return None
    
    def identify_most_relevant_failure(self, info: FailureInfo) -> Dict[str, Any]:
        """
        Identify the most relevant failure from the extracted info.
        
        Returns a dictionary with the primary failure classification.
        """
        if not info.exception_type:
            return {
                "primary_failure": "Unknown",
                "confidence": 0.0,
                "reason": "No exception type detected in log",
            }
        
        # Build relevance score based on available information
        confidence = 0.0
        reasons = []
        
        if info.exception_type and info.exception_type in self.SUPPORTED_TYPES:
            confidence = 0.9
            reasons.append(f"Supported exception type detected: {info.exception_type}")
        
        if info.file_path and Path(info.file_path).exists():
            confidence += 0.05
            reasons.append("Source file exists and was examined")
        
        if info.line_number and info.line_number > 0:
            confidence = min(confidence + 0.05, 1.0)
            reasons.append(f"Line number extracted: {info.line_number}")
        
        if info.error_message:
            confidence = min(confidence + 0.05, 1.0)
            reasons.append("Error message present")
        
        return {
            "primary_failure": info.exception_type or "Unknown",
            "confidence": min(confidence, 1.0),
            "reason": " | ".join(reasons),
        }