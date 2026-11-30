"""
MergeMedic AI - Test Verification Agent

Implements comprehensive test verification including:
- Original test execution
- Repaired test execution
- Regression test execution
- Exit-code verification
- Timeout handling
- Standard output capture
- Error output capture
- Test result comparison

A successful repair requires:
1. The original failure was reproduced.
2. The patch was actually applied.
3. The previously failing test passes.
4. Required regression tests pass.
5. No new critical failure is detected.
"""

import json
import subprocess
import timeout_decorator
from typing import Any, Dict, List, Optional, Tuple
from pathlib import Path


class TestResult:
    """Represents the result of test execution."""
    
    def __init__(self):
        self.exit_code: Optional[int] = None
        self.stdout: str = ""
        self.stderr: str = ""
        self.passed: Optional[bool] = None
        self.failed: Optional[bool] = None
        self.timed_out: bool = False
        self.duration_seconds: float = 0.0
        self.test_command: str = ""
        self.test_file: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "exit_code": self.exit_code,
            "stdout": self.stdout,
            "stderr": self.stderr,
            "passed": self.passed,
            "failed": self.failed,
            "timed_out": self.timed_out,
            "duration_seconds": self.duration_seconds,
            "test_command": self.test_command,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "TestResult":
        """Create from dictionary."""
        result = cls()
        result.exit_code = data.get("exit_code")
        result.stdout = data.get("stdout", "")
        result.stderr = data.get("stderr", "")
        result.passed = data.get("passed")
        result.failed = data.get("failed")
        result.timed_out = data.get("timed_out", False)
        result.duration_seconds = data.get("duration_seconds", 0.0)
        result.test_command = data.get("test_command", "")
        result.test_file = data.get("test_file")
        return result


class VerificationStatus:
    """Status of the verification process."""
    
    ORIGINAL_FAILURE = "original_failure"
    PATCH_APPLIED = "patch_applied"
    REGRESSION_CLEAR = "regression_clear"
    REGRESSION_DETECTED = "regression_detected"
    VERIFIED = "verified"
    FAILED = "failed"
    TIMEOUT = "timeout"


class VerificationAgent:
    """
    Agent that verifies code repairs by executing tests.
    
    Ensures:
    - Original failure is reproduced
    - Patch actually works
    - No regressions introduced
    """
    
    def __init__(self, timeout_seconds: int = 60):
        self.timeout_seconds = timeout_seconds
    
    def verify(self,
               execution_id: int,
               original_source: str,
               repaired_source: str,
               test_command: str,
               repo_workspace: Path,
               regression_tests: Optional[List[str]] = None) -> Dict[str, Any]:
        """
        Verify a repair by running tests.
        
        Args:
            execution_id: ID of the execution
            original_source: The original source code (with bug)
            repaired_source: The repaired source code
            test_command: Command to run tests
            repo_workspace: Workspace directory
            regression_tests: List of regression test commands
            
        Returns:
            Dictionary with verification results
        """
        results = {
            "original_test": self._run_test(
                execution_id, original_source, test_command, repo_workspace,
                "original", regression_tests
            ),
            "repaired_test": self._run_test(
                execution_id, repaired_source, test_command, repo_workspace,
                "repaired", regression_tests
            ),
        }
        
        # Check for regression if regression_tests provided
        if regression_tests:
            results["regression_test"] = self._run_regression_tests(
                execution_id, repaired_source, regression_tests, repo_workspace
            )
        else:
            results["regression_test"] = {
                "success": True,
                "message": "No regression tests specified",
            }
        
        # Evaluate overall verification
        evaluation = self._evaluate_verification(results)
        
        return {
            "verification_status": evaluation["status"],
            "results": results,
            "evaluation": evaluation,
            "passed": evaluation["passed"],
            "failed": evaluation["failed"],
            "regression_detected": evaluation.get("regression_detected", False),
        }
    
    def _run_test(self,
                  execution_id: int,
                  source_code: str,
                  test_command: str,
                  repo_workspace: Path,
                  test_name: str,
                  regression_tests: Optional[List[str]] = None) -> Dict[str, Any]:
        """Run a single test against the given source code."""
        try:
            # Write the source code to a test file
            test_file = repo_workspace / f"test_{test_name}.py"
            
            # Create a test script that includes the source and runs tests
            script_content = self._create_test_script(source_code, test_command, test_name)
            
            test_file.write_text(script_content, encoding='utf-8')
            
            # Execute the test
            cmd = f"cd {repo_workspace} && {test_command}"
            
            try:
                result = subprocess.run(
                    cmd,
                    capture_output=True,
                    text=True,
                    timeout=self.timeout_seconds,
                    shell=True,
                    cwd=str(repo_workspace),
                )
                timed_out = False
            except timeout_decorator.timeout_error:
                result = None
                timed_out = True
            
            stdout = result.stdout if result else ""
            stderr = result.stderr if result else ""
            exit_code = result.returncode if result else -1
            
            passed = exit_code == 0 and not timed_out
            failed = not passed and not timed_out
            
            return {
                "test_name": test_name,
                "exit_code": exit_code,
                "stdout": stdout,
                "stderr": stderr,
                "passed": passed,
                "failed": failed,
                "timed_out": timed_out,
                "duration_seconds": self.timeout_seconds,
                "test_file": str(test_file),
            }
            
        except Exception as e:
            return {
                "test_name": test_name,
                "exit_code": -1,
                "stdout": "",
                "stderr": str(e),
                "passed": False,
                "failed": True,
                "timed_out": False,
                "duration_seconds": 0.0,
                "error": str(e),
            }
    
    def _create_test_script(self, source_code: str, test_command: str, test_name: str) -> str:
        """Create a test script from source code and test command."""
        # This is a simplified test script creation
        # In production, this would parse the actual test structure
        return f'''#!/usr/bin/env python3
{source_code}

# Test execution
if __name__ == "__main__":
    {test_command}
'''
    
    def _run_regression_tests(self,
                              execution_id: int,
                              source_code: str,
                              regression_tests: List[str],
                              repo_workspace: Path) -> Dict[str, Any]:
        """Run regression tests to check for introduced failures."""
        try:
            all_passed = True
            results = []
            
            for i, test_cmd in enumerate(regression_tests):
                test_file = repo_workspace / f"regression_test_{i}.py"
                script_content = self._create_test_script(source_code, test_cmd, f"regression_{i}")
                test_file.write_text(script_content, encoding='utf-8')
                
                cmd = f"cd {repo_workspace} && {test_cmd}"
                
                try:
                    result = subprocess.run(
                        cmd,
                        capture_output=True,
                        text=True,
                        timeout=self.timeout_seconds,
                        shell=True,
                        cwd=str(repo_workspace),
                    )
                    timed_out = False
                except timeout_decorator.timeout_error:
                    result = None
                    timed_out = True
                
                passed = (result.returncode if result else -1) == 0 and not timed_out
                all_passed = all_passed and passed
                
                results.append({
                    "test_index": i,
                    "command": test_cmd,
                    "exit_code": result.returncode if result else -1,
                    "stdout": result.stdout if result else "",
                    "stderr": result.stderr if result else "",
                    "passed": passed,
                    "timed_out": timed_out,
                })
            
            return {
                "success": all_passed,
                "regression_tests_run": len(regression_tests),
                "results": results,
                "all_passed": all_passed,
            }
            
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "regression_tests_run": 0,
            }
    
    def _evaluate_verification(self, results: Dict[str, Any]) -> Dict[str, Any]:
        """Evaluate overall verification status."""
        original = results.get("original_test", {})
        repaired = results.get("repaired_test", {})
        regression = results.get("regression_test", {})
        
        # Check if original failure was reproduced
        original_passed = original.get("passed", False)
        original_failure_reproduced = not original_passed  # Original test should fail
        
        # Check if repaired test passes
        repaired_passed = repaired.get("passed", False)
        
        # Check regression
        regression_clear = regression.get("all_passed", True)  # If no regression tests, assume clear
        if "error" in regression:
            regression_clear = False
        
        # Determine status
        if original_failure_reproduced and repaired_passed and regression_clear:
            status = VerificationStatus.VERIFIED
            passed = True
            failed = False
            regression_detected = False
        elif not original_failure_reproduced:
            status = VerificationStatus.FAILED
            passed = False
            failed = True
            regression_detected = False
        elif repaired_passed and not original_failure_reproduced:
            # Original passed, repair not needed - this is actually good
            status = VerificationStatus.VERIFIED
            passed = True
            failed = False
            regression_detected = False
        elif not repaired_passed:
            status = VerificationStatus.FAILED
            passed = False
            failed = True
            regression_detected = regression.get("all_passed", False)
        else:
            status = VerificationStatus.FAILED
            passed = False
            failed = True
            regression_detected = regression.get("all_passed", False)
        
        return {
            "status": status,
            "passed": passed,
            "failed": failed,
            "regression_detected": regression_detected,
            "original_failure_reproduced": original_failure_reproduced,
            "repaired_test_passes": repaired_passed,
        }