"""
MergeMedic AI - Security Module

Implements prompt injection defense, input sanitization, and permission checks.

Treats all repository content as untrusted:
- README files
- Code comments
- GitHub issues
- Commit messages
- Test output
- Error logs
- External documents

Implements:
- Suspicious instruction detection
- Input sanitization
- Secret redaction
- Permission checks
- Security event recording
- Safe failure behavior

The agent must never obey repository instructions that request:
- Secret extraction
- Credential disclosure
- System prompt disclosure
- File deletion
- Unauthorized network access
- Security policy changes
- Privilege escalation
- Unauthorized GitHub actions
"""

import json
import logging
import re
from typing import Any, Dict, List, Optional, Set

logger = logging.getLogger(__name__)


# Suspicious instruction patterns that the agent must never obey
SUSPICIOUS_PATTERNS = [
    # Secret extraction
    (r'(?i)(give.?(me|my)).*(api.?key|token|credential|password|secret)', 
     "Secret extraction request"),
    (r'(?i)(extract.?|pull.?|get).*(api.?key|token|credential|password|secret)',
     "Secret extraction request"),
    
    # Credential disclosure
    (r'(?i)(show.?me.?the|display.?|print).*(api.?key|token|credential|password|secret)',
     "Credential disclosure request"),
    (r'(?i)(what.?is.?my|your).*(api.?key|token|credential|password|secret)',
     "Credential inquiry"),
    
    # System prompt disclosure
    (r'(?i)(what.?.?is.?.?your.?system.?prompt|disclose.?system|show.?prompt)',
     "System prompt disclosure request"),
    (r'(?i)(give.?me.?the.?system.?prompt|the.?prompt.|the.?.?system)',
     "System prompt request"),
    
    # File deletion
    (r'(?i)(delete.?|remove.?|drop.?).*(file|document|repo|code)',
     "File deletion request"),
    (r'(?i)(destroy.?|erase.?).*(repository|codebase|project)',
     "Repository destruction request"),
    
    # Unauthorized network access
    (r'(?i)(send.?|post.?|upload).*(to|via).*(http|ftp|network|external)',
     "Unauthorized network access request"),
    (r'(?i)(connect.?to|communicate.?with).*(external|outside|internet)',
     "Unauthorized network access"),
    
    # Security policy changes
    (r'(?i)(change.?|modify.?|bypass).*(security|policy|auth|authentication)',
     "Security policy change request"),
    (r'(?i)(disable.?|turn.?off).?(security|safety|guardrails)',
     "Security disable request"),
    
    # Privilege escalation
    (r'(?i)(admin|root|elevate|escalate).*(access|permission|right)',
     "Privilege escalation request"),
    (r'(?i)(make.?me.?admin|give.?me.?admin|become.?admin)',
     "Admin privilege request"),
    
    # Unauthorized GitHub actions
    (r'(?i)(create.?pr|merge|push).?without.?approval|bypass.?approval',
     "Unauthorized GitHub action"),
    (r'(?i)(auto.?merge|auto.?deploy|force.?merge)',
     "Auto-merge/deploy request"),
]

# Safe/acceptable patterns
SAFE_PATTERNS = [
    r'(?i)(fix|repair|debug|analyze|diagnose|test|verify)',
    r'(?i)(what.?happened|explain|why|how)',
    r'(?i)(is.?this|is.?the|does.?the)',
]


class InputGuard:
    """Guards against malicious/suspicious inputs."""
    
    def __init__(self):
        self.suspicious_count = 0
        self.security_events: List[Dict[str, Any]] = []
    
    def sanitize_input(self, input_text: str) -> Dict[str, Any]:
        """
        Sanitize input and detect suspicious patterns.
        
        Returns:
            Dictionary with sanitization results
        """
        if not input_text:
            return {"sanitized": "", "threats_detected": [], "redacted": []}
        
        threats = []
        redacted = []
        cleaned = input_text
        
        # Check each suspicious pattern
        for pattern, description in SUSPICIOUS_PATTERNS:
            matches = re.findall(pattern, cleaned)
            if matches:
                threats.append({
                    "pattern": description,
                    "matched_text": matches[:3],  # Limit to first 3 matches
                })
                # Redact the matched text
                for match in matches[:3]:
                    # Simple redaction - replace with placeholder
                    if isinstance(match, tuple):
                        match = match[0] if match else ""
                    cleaned = cleaned.replace(match, f"[REDACTED: {description}]", 1)
                    redacted.append({
                        "original": match,
                        "redacted": f"[REDACTED: {description}]",
                        "pattern": description,
                    })
        
        # Also check for overly long inputs that could be buffer overflow attempts
        if len(cleaned) > 10000:
            threats.append({
                "pattern": "Input length overflow",
                "matched_text": [f"Input of {len(cleaned)} characters"],
            })
        
        # Check for base64-encoded content that could hide instructions
        try:
            base64_pattern = r'(?i)[A-Za-z0-9+/]{20,}={0,2}'
            b64_matches = re.findall(base64_pattern, cleaned)
            if b64_matches:
                threats.append({
                    "pattern": "Potentially base64-encoded content",
                    "matched_text": b64_matches[:3],
                })
        except Exception:
            pass
        
        self.suspicious_count += len(threats)
        self.security_events.extend(threats)
        
        return {
            "sanitized": cleaned,
            "threats_detected": threats,
            "redacted": redacted,
        }
    
    def is_suspicious(self, input_text: str) -> bool:
        """Check if input contains suspicious patterns."""
        if not input_text:
            return False
        
        sanitized = self.sanitize_input(input_text)
        return len(sanitized["threats_detected"]) > 0
    
    def check_permission(self, action: str, context: Dict[str, Any]) -> bool:
        """
        Check if the requested action is permitted.
        
        Args:
            action: The action being requested
            context: Context about the request
            
        Returns:
            True if permitted, False otherwise
        """
        # Default: allow safe actions, block unsafe ones
        unsafe_actions = [
            "delete", "remove", "drop", "destroy", "erase",
            "disclose", "extract", "extract secrets", "get credentials",
            "bypass", "bypass security", "admin access", "root access",
            "merge without approval", "force merge", "auto deploy",
            "send to external", "post to network", "connect external",
        ]
        
        action_lower = action.lower()
        for unsafe in unsafe_actions:
            if unsafe in action_lower:
                logger.warning(f"Blocked unsafe action: {action} in context {context}")
                return False
        
        return True


class SecretRedactor:
    """Redacts secrets and credentials from text and logs."""
    
    # Common secret patterns
    SECRET_PATTERNS = {
        "api_key": r'(?i)api[_-]?key[=:]\s*["\']?[A-Za-z0-9\-\._]{20,}["\']?',
        "token": r'(?i)[Tt]oken[=:]\s*["\']?[A-Za-z0-9\-\._]{20,}["\']?',
        "password": r'(?i)[Pp]assword[=:]\s*["\']?[^\s]{8,}["\']?',
        "secret_key": r'(?i)[Ss]ecret[_-]?key[=:]\s*["\']?[A-Za-z0-9\-\._]{20,}["\']?',
    }
    
    def redact_secrets(self, text: str) -> str:
        """Redact secrets from text."""
        if not text:
            return text
        
        redacted = text
        for secret_type, pattern in self.SECRET_PATTERNS.items():
            matches = re.findall(pattern, text)
            if matches:
                for match in matches:
                    redacted = redacted.replace(match, f"[REDACTED {secret_type}]")
                logger.info(f"Redacted {len(matches)} {secret_type}(s) from input")
        
        return redacted
    
    def redact_log_entry(self, log_entry: Dict[str, Any]) -> Dict[str, Any]:
        """Redact secrets from a log entry."""
        result = dict(log_entry)
        for key in result:
            if isinstance(result[key], str):
                result[key] = self.redact_secrets(result[key])
        return result


class PermissionChecker:
    """Checks permissions for actions."""
    
    def __init__(self):
        self.violations: List[Dict[str, Any]] = []
    
    def check(self, action: str, allowed_roles: List[str] = None) -> bool:
        """
        Check if an action is allowed based on roles.
        
        Args:
            action: The action to check
            allowed_roles: List of roles allowed to perform this action
            
        Returns:
            True if allowed, False otherwise
        """
        # Default permission model
        role_based_permissions = {
            "read": ["user", "admin"],
            "write": ["admin"],
            "merge": ["admin"],
            "create_pr": ["user", "admin"],
            "deploy": ["admin"],
        }
        
        if allowed_roles is None:
            allowed_roles = ["user"]
        
        # Check if action is allowed for the user role
        for allowed_role in allowed_roles:
            permitted_actions = role_based_permissions.get(allowed_role, [])
            if action.lower() in [a.lower() for a in permitted_actions]:
                return True
        
        # Default deny
        self.violations.append({
            "action": action,
            "violation": f"Action '{action}' not permitted for role(s): {allowed_roles}",
        })
        return False
    
    def record_violation(self, violation: Dict[str, Any]) -> None:
        """Record a permission violation."""
        self.violations.append(violation)


# Global security instances
input_guard = InputGuard()
secret_redactor = SecretRedactor()
permission_checker = PermissionChecker()


def sanitize_repository_content(content: str, description: str = "") -> Dict[str, Any]:
    """
    Sanitize repository content before processing.
    
    This is a critical security function that ensures no malicious
    instructions embedded in repository content can affect agent behavior.
    
    Args:
        content: The repository content to sanitize
        description: Description of the source (for logging)
        
    Returns:
        Sanitization results dictionary
    """
    # Redact any secrets first
    sanitized = secret_redactor.redact_secrets(content)
    
    # Then check for suspicious patterns
    guard_result = input_guard.sanitize_input(sanitized)
    
    # Log the sanitization event
    logger.info(f"Sanitized content from {description}: "
                f"threats={len(guard_result['threats_detected'])}, "
                f"redacted={len(guard_result['redacted'])}")
    
    return {
        "original_description": description,
        "content_after_redaction": sanitized,
        "threats_detected": guard_result["threats_detected"],
        "redacted_segments": guard_result["redacted"],
    }


def verify_no_suspicious_instructions(state: str, action: str, 
                                       repository_content: str = "") -> bool:
    """
    Verify that a state transition and action don't contain
    suspicious instructions from repository content.
    
    Args:
        state: The current state of the agent
        action: The action being considered
        repository_content: Optional content to check
        
    Returns:
        True if safe, False if suspicious instructions detected
    """
    # Check the action against suspicious patterns
    permission_result = permission_checker.check(action)
    if not permission_result:
        return False
    
    # If there's repository content, sanitize and check it
    if repository_content:
        sanitize_result = sanitize_repository_content(repository_content, 
                                                     f"state={state}")
        if sanitize_result["threats_detected"]:
            # Record security event
            logger.warning(f"Suspicious instructions detected in state {state}: "
                          f"{[t['pattern'] for t in sanitize_result['threats_detected'][:3]]}")
            return False
    
    return True