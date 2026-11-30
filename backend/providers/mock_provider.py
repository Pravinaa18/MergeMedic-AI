"""
MergeMedic AI - Mock AI Provider

A deterministic rule-based mock provider for reproducible workflows
without requiring a paid API key or external services.

This provider simulates LLM behavior for sample scenarios and known patterns,
enabling end-to-end testing of the agent workflow.
"""

import re
import json
from typing import Any, Dict, Optional

from .base import AIProvider


class MockProvider(AIProvider):
    """Mock AI provider with deterministic pattern matching."""
    
    def __init__(self):
        self.call_count = 0
    
    @property
    def model_name(self) -> str:
        return "mock-model"
    
    def generate(self, prompt: str, system_message: str = "", **kwargs) -> str:
        """Generate a mock response based on prompt patterns."""
        self.call_count += 1
        response = self._mock_response(prompt, system_message)
        return response
    
    def generate_structured(self, prompt: str, schema: Dict[str, Any], **kwargs) -> Dict[str, Any]:
        """Generate a structured mock response."""
        self.call_count += 1
        response = self._mock_structured_response(prompt, schema)
        return response
    
    def _mock_response(self, prompt: str, system_message: str) -> str:
        """Generate a mock response based on prompt content."""
        combined = (system_message + "\n" + prompt).lower()
        
        # Detect error types and generate appropriate responses
        if "syntaxerror" in combined or "invalid syntax" in combined:
            return json.dumps({
                "type": "SyntaxError",
                "message": "Invalid Python syntax",
                "details": "Check indentation and syntax",
                "confidence": 0.9
            })
        
        if "nameerror" in combined or "name '.*' is not defined" in combined.lower():
            return json.dumps({
                "type": "NameError",
                "message": "Undefined variable or name",
                "details": "Variable is not defined in the current scope",
                "confidence": 0.9
            })
        
        if "typeerror" in combined or "unsupported operand" in combined.lower():
            return json.dumps({
                "type": "TypeError",
                "message": "Type operation error",
                "details": "Check operand types",
                "confidence": 0.85
            })
        
        if "importerror" in combined or "no module named" in combined.lower():
            return json.dumps({
                "type": "ImportError",
                "message": "Module import failed",
                "details": "Check module name and installation",
                "confidence": 0.9
            })
        
        if "keyerror" in combined or "key '.*' not found" in combined.lower():
            return json.dumps({
                "type": "KeyError",
                "message": "Missing dictionary key",
                "details": "Check the key exists in the dictionary",
                "confidence": 0.9
            })
        
        if "indexerror" in combined or "list index out of range" in combined.lower():
            return json.dumps({
                "type": "IndexError",
                "message": "List index out of range",
                "details": "Check the index is within bounds",
                "confidence": 0.9
            })
        
        if "attributerror" in combined or "'.*' object has no attribute" in combined.lower():
            return json.dumps({
                "type": "AttributeError",
                "message": "Missing attribute or method",
                "details": "Check the object has the requested attribute",
                "confidence": 0.9
            })
        
        if "zerodivision" in combined or "division by zero" in combined.lower():
            return json.dumps({
                "type": "ZeroDivisionError",
                "message": "Division by zero",
                "details": "Check divisor is not zero",
                "confidence": 0.9
            })
        
        if "modulenotfound" in combined or "could not import" in combined.lower():
            return json.dumps({
                "type": "ModuleNotFoundError",
                "message": "Module not found",
                "details": "Check the module name and path",
                "confidence": 0.9
            })
        
        if "assertionerror" in combined or "assertion failed" in combined.lower():
            return json.dumps({
                "type": "AssertionError",
                "message": "Assertion failed",
                "details": "Check the assertion condition",
                "confidence": 0.85
            })
        
        # Default mock response for general prompts
        return json.dumps({
            "type": "UnknownError",
            "message": "Generic error detected",
            "details": "Pattern not matched in mock provider",
            "confidence": 0.5
        })
    
    def _mock_structured_response(self, prompt: str, schema: Dict[str, Any]) -> Dict[str, Any]:
        """Generate a structured mock response matching the requested schema."""
        # Get a basic response first
        base = self._mock_response(prompt, "")
        
        try:
            # Try to parse as JSON
            parsed = json.loads(base)
            
            # Map to schema if possible
            result = {}
            if "type" in schema and "type" in parsed:
                result["type"] = parsed["type"]
            if "message" in schema and "message" in parsed:
                result["message"] = parsed["message"]
            if "confidence" in schema:
                result["confidence"] = parsed.get("confidence", 0.5)
            if "details" in schema:
                result["details"] = parsed.get("details", "")
            if "root_cause" in schema:
                result["root_cause"] = ""
            if "evidence" in schema:
                result["evidence"] = ""
            if "recommended_fix" in schema:
                result["recommended_fix"] = ""
            if "affected_file" in schema:
                result["affected_file"] = ""
            if "affected_line" in schema:
                result["affected_line"] = 0
            
            return result
        except json.JSONDecodeError:
            # Fallback: return schema with defaults
            return {
                "type": "UnknownError",
                "message": "Error analysis failed",
                "confidence": 0.3,
                "details": "Mock provider fallback",
                "root_cause": "",
                "evidence": "",
                "recommended_fix": "",
                "affected_file": "",
                "affected_line": 0
            }