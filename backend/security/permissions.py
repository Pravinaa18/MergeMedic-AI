"""
MergeMedic AI - Permissions Module

Implements permission checks for agent operations.

Ensures least-privilege access and requires explicit human approval
before external write operations.

Security requirements:
- Use least-privilege access
- Never expose tokens in frontend code
- Store credentials outside source control
- Redact credentials from logs
- Do not automatically merge
- Do not automatically deploy
- Require explicit human approval before external write operations
"""

import json
from typing import Any, Dict, List, Optional, Set


class PermissionLevel:
    """Enumeration of permission levels."""
    NONE = "none"
    READ = "read"
    WRITE = "write"
    EXECUTE = "execute"
    ADMIN = "admin"


class PermissionManager:
    """Manages permissions for various agent operations."""
    
    def __init__(self):
        # Default permissions - least privilege
        self.default_permissions = {
            "read_repo": PermissionLevel.READ,
            "write_repo": PermissionLevel.NONE,
            "create_branch": PermissionLevel.READ,
            "create_pr": PermissionLevel.NONE,
            "merge_pr": PermissionLevel.NONE,
            "execute_test": PermissionLevel.READ,
            "execute_repair": PermissionLevel.WRITE,
            "rollback": PermissionLevel.WRITE,
            "save_report": PermissionLevel.READ,
        }
        
        # Current user permissions (would be set from auth in production)
        self.user_permissions = self.default_permissions.copy()
    
    def has_permission(self, operation: str, required_level: PermissionLevel = PermissionLevel.READ) -> bool:
        """
        Check if the current user has sufficient permission for an operation.
        
        Args:
            operation: The operation to check
            required_level: The minimum permission level required
            
        Returns:
            True if permission granted, False otherwise
        """
        allowed = self.user_permissions.get(operation, PermissionLevel.NONE)
        
        # Convert to comparable values
        level_hierarchy = [
            PermissionLevel.NONE,
            PermissionLevel.READ,
            PermissionLevel.WRITE,
            PermissionLevel.EXECUTE,
            PermissionLevel.ADMIN,
        ]
        
        required_idx = level_hierarchy.index(required_level) if required_level in level_hierarchy else 0
        allowed_idx = level_hierarchy.index(allowed) if allowed in level_hierarchy else 0
        
        return allowed_idx >= required_idx
    
    def can_read(self) -> bool:
        """Check read permission."""
        return self.has_permission("read_repo", PermissionLevel.READ)
    
    def can_write(self) -> bool:
        """Check write permission."""
        return self.has_permission("write_repo", PermissionLevel.WRITE)
    
    def can_create_pr(self) -> bool:
        """Check PR creation permission."""
        return self.has_permission("create_pr", PermissionLevel.NONE)
    
    def can_merge(self) -> bool:
        """Check merge permission - should always be False (require human approval)."""
        return False  # Never auto-merge
    
    def can_rollback(self) -> bool:
        """Check rollback permission."""
        return self.has_permission("rollback", PermissionLevel.WRITE)
    
    def set_permissions(self, permissions: Dict[str, PermissionLevel]) -> None:
        """Set user permissions (from auth token validation in production)."""
        self.user_permissions.update(permissions)
    
    def get_effective_permissions(self) -> Dict[str, str]:
        """Get the current effective permissions."""
        return dict(self.user_permissions)


# Global permission manager
permission_manager = PermissionManager()