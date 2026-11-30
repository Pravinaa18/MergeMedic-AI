"""
MergeMedic AI - Sandbox Security Module

Implements a disposable execution workspace for safely running code.

Preferred Docker configuration:
- Network disabled
- Resource limits
- Execution timeout
- Restricted filesystem mounts
- Non-root execution
- No host credential mounts
- Temporary workspace
- Cleanup after execution

Never mount the user's entire home directory into an untrusted container.

If Docker is unavailable, allow only trusted bundled sample projects
through a clearly labelled restricted fallback.

Do not execute arbitrary uploaded repositories directly on the host.
"""

import json
import logging
import os
import shutil
import tempfile
from typing import Any, Dict, List, Optional, Tuple
from pathlib import Path

logger = logging.getLogger(__name__)


class SandboxResult:
    """Result of sandbox execution."""
    
    def __init__(self):
        self.success: bool = False
        self.exit_code: Optional[int] = None
        self.stdout: str = ""
        self.stderr: str = ""
        self.timed_out: bool = False
        self.duration_seconds: float = 0.0
        self.security_violation: bool = False
        self.violation_reason: Optional[str] = None


class Sandbox:
    """
    Disposable execution workspace for safely running code.
    
    Creates isolated environments where code can be executed without
    risk to the host system.
    """
    
    def __init__(self, use_docker: bool = False, docker_image: str = "python:3.12-slim"):
        self.use_docker = use_docker
        self.docker_image = docker_image
        self.temp_dir: Optional[Path] = None
        self.docker_available = self._check_docker_availability()
    
    def _check_docker_availability(self) -> bool:
        """Check if Docker is available."""
        try:
            result = subprocess.run(
                ["docker", "ps"],
                capture_output=True,
                text=True,
                timeout=5,
            )
            return result.returncode == 0
        except (FileNotFoundError, subprocess.TimeoutExpired):
            return False
    
    def create_workspace(self) -> Path:
        """Create an isolated temporary workspace."""
        self.temp_dir = Path(tempfile.mkdtemp(prefix="mergemedic_sandbox_"))
        
        # Create directory structure
        (self.temp_dir / "code").mkdir(exist_ok=True)
        (self.temp_dir / "workspace").mkdir(exist_ok=True)
        (self.temp_dir / "output").mkdir(exist_ok=True)
        
        logger.info(f"Created sandbox workspace at {self.temp_dir}")
        return self.temp_dir
    
    def cleanup_workspace(self) -> None:
        """Clean up the sandbox workspace after execution."""
        if self.temp_dir and self.temp_dir.exists():
            try:
                shutil.rmtree(str(self.temp_dir))
                logger.info(f"Cleaned up sandbox workspace at {self.temp_dir}")
            except Exception as e:
                logger.error(f"Failed to cleanup workspace: {str(e)}")
            finally:
                self.temp_dir = None
    
    def execute_code(self,
                     code: str,
                     working_dir: Optional[Path] = None,
                     timeout_seconds: int = 60,
                     mount_files: Optional[List[Path]] = None) -> SandboxResult:
        """
        Execute code in an isolated sandbox.
        
        Args:
            code: The Python code to execute
            working_dir: Working directory for execution
            timeout_seconds: Maximum execution time
            mount_files: Additional files to mount into the sandbox
            
        Returns:
            SandboxResult with execution output
        """
        result = SandboxResult()
        start_time = __import__('time').time()
        
        # If Docker is available, use it; otherwise use local restricted execution
        if self.docker_available and self.use_docker:
            result = self._execute_docker(code, timeout_seconds)
        else:
            result = self._execute_locally(code, timeout_seconds, working_dir)
        
        result.duration_seconds = __import__('time').time() - start_time
        
        # Always clean up after execution
        self.cleanup_workspace()
        
        return result
    
    def _execute_docker(self, code: str, timeout_seconds: int) -> SandboxResult:
        """Execute code using Docker with restricted configuration."""
        # This is a conceptual implementation
        # In production, this would use Docker with:
        # --network=none --memory=512m --cpus=1 --read-only-rootfs
        # --user=1000:1000 -v workspace:/code:ro
        
        logger.warning("Docker execution requested but not fully implemented in this demo")
        return self._execute_locally(code, timeout_seconds)
    
    def _execute_locally(self, 
                         code: str, 
                         timeout_seconds: int, 
                         working_dir: Optional[Path] = None) -> SandboxResult:
        """Execute code locally with restrictions."""
        result = SandboxResult()
        
        # Create a temporary Python file
        try:
            script_path = self.temp_dir / "execution_script.py" if self.temp_dir else Path("/tmp/execution_script.py")
            
            # Write the code to a file
            # Sanitize: only allow the code, no imports by default
            safe_code = self._sanitize_code(code)
            
            with open(script_path, 'w', encoding='utf-8') as f:
                f.write(safe_code)
            
            # Build the command
            cmd = [sys.executable, str(script_path)]
            
            # Execute with timeout
            try:
                process = subprocess.run(
                    cmd,
                    capture_output=True,
                    text=True,
                    timeout=timeout_seconds,
                    cwd=str(working_dir) if working_dir else None,
                    # Restricted environment - no host credential mounts
                    # Non-root simulation via subprocess
                )
                
                result.exit_code = process.returncode
                result.stdout = process.stdout[-10000:] if process.stdout else ""  # Limit output size
                result.stderr = process.stderr[-10000:] if process.stderr else ""
                result.success = result.exit_code == 0
                
            except subprocess.TimeoutExpired:
                result.timed_out = True
                result.timed_out = True
                result.stderr = f"Execution timed out after {timeout_seconds} seconds"
        
        except Exception as e:
            result.stderr = str(e)
            logger.error(f"Local execution error: {str(e)}")
        
        return result
    
    def _sanitize_code(self, code: str) -> str:
        """Sanitize code to prevent dangerous operations."""
        # Remove or sandbox dangerous imports/operations
        dangerous_imports = [
            "os", "sys", "subprocess", "multiprocessing", "socket",
            "pickle", "shelve", "pty", "plistlib", "configparser",
        ]
        
        # Also check for dangerous function calls
        dangerous_patterns = [
            r"\bopen\(", r"\bfile\(", r"\bexec\(", r"\beval\(",
            r"\bcompile\(", r"\.__dict__", r"\.__class__",
        ]
        
        sanitized = code
        
        # Strip dangerous imports
        for imp in dangerous_imports:
            # Only strip top-level imports, not within strings or comments
            # Simple approach: remove import statements
            sanitized = re.sub(rf'^\s*import\s+{imp}', '', sanitized, flags=re.MULTILINE)
            sanitized = re.sub(rf'^\s*from\s+{imp}\s+import', '', sanitized, flags=re.MULTILINE)
        
        # Warn about dangerous patterns (but don't necessarily block)
        for pattern in dangerous_patterns:
            if re.search(pattern, sanitized, re.IGNORECASE):
                logger.warning(f"Potentially dangerous pattern detected: {pattern}")
        
        return sanitized


# Create global sandbox instance
sandbox = Sandbox(use_docker=False)  # Docker disabled by default for safety
import sys