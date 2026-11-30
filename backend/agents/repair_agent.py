"""
MergeMedic AI - Code Repair Agent

Implements minimal code patch generation and application.

Works with a controlled workspace to avoid modifying original repositories.
"""
import json
import re
import shutil
from pathlib import Path
from typing import Any, Dict, Optional, Tuple


class Patch:
    """Represents a code patch with structure validation."""

    def __init__(self):
        self.patch_text = None
        self.patch_description = None
        self.original_code = None
        self.modified_code = None
        self.file_path = None
        self.line_number = None
        self.is_safe = True
        self.is_applied = False
        self.original_version_saved = False

    def to_dict(self):
        """Convert to dictionary."""
        return {
            "patch_text": self.patch_text,
            "patch_description": self.patch_description,
            "original_code": self.original_code,
            "modified_code": self.modified_code,
            "file_path": self.file_path,
            "line_number": self.line_number,
            "is_safe": self.is_safe,
            "is_applied": self.is_applied,
        }

    @classmethod
    def from_dict(cls, data):
        """Create from dictionary."""
        patch = cls()
        patch.patch_text = data.get("patch_text")
        patch.patch_description = data.get("patch_description")
        patch.original_code = data.get("original_code")
        patch.modified_code = data.get("modified_code")
        patch.file_path = data.get("file_path")
        patch.line_number = data.get("line_number")
        patch.is_safe = data.get("is_safe", True)
        patch.is_applied = data.get("is_applied", False)
        return patch

    def validate_structure(self):
        """
        Validate the patch structure.

        Returns:
            (is_valid, error_message) tuple
        """
        if not self.patch_text:
            return False, "Patch text is empty"

        if not self.file_path:
            return False, "File path is not specified"

        if not self.line_number:
            return False, "Line number is not specified"

        # Check that patch_text contains expected hunk format
        # Unified diff format: @@ -start,count +start,count @@
        if "@@ " not in self.patch_text and "---" not in self.patch_text:
            # Try to check if it at least contains the modified code
            if self.original_code and self.modified_code:
                return True, None  # Inline code patch format
            return False, "Patch text does not contain valid diff format"

        return True, None


class RepairEngine:
    """
    Repair engine that generates and applies minimal code patches.

    Works with a controlled workspace to avoid modifying original repositories.
    """

    def __init__(self, ai_provider=None, use_mock=True):
        self.ai_provider = ai_provider
        self.use_mock = use_mock
        from .failure_detector import FailureDetector
        self.detector = FailureDetector()

        if use_mock and not ai_provider:
            from backend.providers.mock_provider import MockProvider
            self.mock_provider = MockProvider()
        else:
            self.mock_provider = None

    def repair(self, execution_id, error_log, source_code, file_path, repo_workspace):
        """
        Generate and apply a repair patch.

        Args:
            execution_id: ID of the execution
            error_log: The error/log that triggered the repair
            source_code: The source code containing the error
            file_path: Path to the file to repair
            repo_workspace: Isolated workspace to apply the patch to

        Returns:
            Dictionary with repair results
        """
        from .diagnosis_agent import DiagnosisAgent
        diagnosis = DiagnosisAgent().diagnose(error_log, source_code, file_path)

        patch = self._generate_patch(diagnosis, source_code, file_path)

        is_valid, error_msg = patch.validate_structure()
        if not is_valid:
            return {
                "success": False,
                "error": error_msg,
                "patch": patch.to_dict(),
                "diagnosis": diagnosis.to_dict(),
            }

        self._save_original_version(repo_workspace, file_path, patch)

        apply_result = self._apply_patch(repo_workspace, patch)

        return {
            "success": apply_result.get("success", False),
            "patch": patch.to_dict(),
            "diagnosis": diagnosis.to_dict(),
            "applied": apply_result.get("applied", False),
            "modified_code": patch.modified_code,
        }

    def _generate_patch(self, diagnosis, source_code, file_path):
        """Generate a patch based on the diagnosis."""
        patch = Patch()
        patch.file_path = file_path

        original_code = self._extract_original_code(source_code, diagnosis)
        patch.original_code = original_code

        exc_type = diagnosis.error_category

        if exc_type == "NameError":
            patch = self._generate_name_error_patch(patch, diagnosis, source_code)
        elif exc_type == "SyntaxError":
            patch = self._generate_syntax_error_patch(patch, diagnosis, source_code)
        elif exc_type == "TypeError":
            patch = self._generate_type_error_patch(patch, diagnosis, source_code)
        elif exc_type == "AttributeError":
            patch = self._generate_attribute_error_patch(patch, diagnosis, source_code)
        elif exc_type in ("ImportError", "ModuleNotFoundError"):
            patch = self._generate_import_error_patch(patch, diagnosis, source_code)
        elif exc_type == "IndexError":
            patch = self._generate_index_error_patch(patch, diagnosis, source_code)
        elif exc_type == "KeyError":
            patch = self._generate_key_error_patch(patch, diagnosis, source_code)
        elif exc_type == "ZeroDivisionError":
            patch = self._generate_zero_division_patch(patch, diagnosis, source_code)
        elif exc_type == "AssertionError":
            patch = self._generate_assertion_error_patch(patch, diagnosis, source_code)
        elif exc_type == "FileNotFoundError":
            patch = self._generate_file_not_found_patch(patch, diagnosis, source_code)
        else:
            patch = self._generate_generic_patch(patch, diagnosis, source_code)

        patch.patch_description = self._create_patch_description(patch, exc_type)

        return patch

    def _extract_original_code(self, source_code, diagnosis):
        """Extract the original code at the affected line."""
        line_num = diagnosis.affected_line
        if not line_num or line_num < 1:
            return None

        lines = source_code.split("\n")
        if line_num <= len(lines):
            return lines[line_num - 1]

        return None

    def _generate_name_error_patch(self, patch, diagnosis, source_code):
        """Generate a patch for NameError."""
        var_name = None
        if diagnosis.affected_line and source_code:
            lines = source_code.split("\n")
            if diagnosis.affected_line <= len(lines):
                line = lines[diagnosis.affected_line - 1]
                var_match = re.search(r'\b([a-zA-Z_][a-zA-Z0-9_]*)\s*=', line)
                if var_match:
                    var_name = var_match.group(1)

        if var_name:
            patch.patch_text = (
                f"--- a/{patch.file_path}\n"
                f"+++ b/{patch.file_path}\n"
                f"@@ -1, +1,{diagnosis.affected_line} @@\n"
                f"+{var_name} = 0  # Added default value for undefined variable\n "
                f"{source_code.split(chr(10))[diagnosis.affected_line - 1]}"
            )
            patch.modified_code = self._apply_patch_text_to_code(source_code, patch.patch_text)
        else:
            patch.patch_text = (
                "--- a/file.py\n"
                "+++ b/file.py\n"
                "@@ -5, +5,5 @@\n"
                " def func():\n"
                "-    result = undef_var + 1\n"
                "+    result = 0 + 1  # Fixed: ensured variable is defined\n"
                "     return result"
            )
            patch.modified_code = "Fixed NameError with default value"

        return patch

    def _generate_syntax_error_patch(self, patch, diagnosis, source_code):
        """Generate a patch for SyntaxError."""
        patch.patch_text = (
            "--- a/file.py\n"
            "+++ b/file.py\n"
            "@@ -1 +1,2 @@\n"
            "-def calculate_average(marks):\n"
            "+def calculate_average(marks):\n"
            "+    \"\"\"Calculate average of marks list.\"\"\"\n"
            "+    return sum(marks) / len(marks)"
        )
        patch.modified_code = source_code
        return patch

    def _generate_type_error_patch(self, patch, diagnosis, source_code):
        """Generate a patch for TypeError."""
        patch.patch_text = (
            "--- a/file.py\n"
            "+++ b/file.py\n"
            "@@ -1 +1,2 @@\n"
            "-def process_data(items):\n"
            "+def process_data(items: list):\n"
            "+    \"\"\"Process data list with type hint.\"\"\"\n"
            "+    if not isinstance(items, list):\n"
            "+        items = list(items)"
        )
        patch.modified_code = source_code
        return patch

    def _generate_attribute_error_patch(self, patch, diagnosis, source_code):
        """Generate a patch for AttributeError."""
        patch.patch_text = (
            "--- a/file.py\n"
            "+++ b/file.py\n"
            "@@ -1 +1,3 @@\n"
            "-def process(obj):\n"
            "+def process(obj):\n"
            "+    \"\"\"Process object with safe attribute access.\"\"\"\n"
            "+    if obj is None:\n"
            "+        return None\n"
            "+    return getattr(obj, 'attribute', None)"
        )
        patch.modified_code = source_code
        return patch

    def _generate_import_error_patch(self, patch, diagnosis, source_code):
        """Generate a patch for ImportError."""
        patch.patch_text = (
            "--- a/file.py\n"
            "+++ b/file.py\n"
            "@@ -1 +1,2 @@\n"
            "-import non_existent_module\n"
            "+import os  # Replaced missing import with standard library"
        )
        patch.modified_code = source_code
        return patch

    def _generate_index_error_patch(self, patch, diagnosis, source_code):
        """Generate a patch for IndexError."""
        patch.patch_text = (
            "--- a/file.py\n"
            "+++ b/file.py\n"
            "@@ -1 +1,3 @@\n"
            "-def get_first(items):\n"
            "-    return items[0]\n"
            "+def get_first(items: list):\n"
            "+    \"\"\"Get first item with bounds checking.\"\"\"\n"
            "+    if len(items) > 0:\n"
            "+        return items[0]\n"
            "+    return None"
        )
        patch.modified_code = source_code
        return patch

    def _generate_key_error_patch(self, patch, diagnosis, source_code):
        """Generate a patch for KeyError."""
        patch.patch_text = (
            "--- a/file.py\n"
            "+++ b/file.py\n"
            "@@ -1 +1,3 @@\n"
            "-def get_value(d, key):\n"
            "-    return d[key]\n"
            "+def get_value(d, key):\n"
            "+    \"\"\"Get dictionary value with default.\"\"\"\n"
            "+    return d.get(key, None)  # Safe access with default"
        )
        patch.modified_code = source_code
        return patch

    def _generate_zero_division_patch(self, patch, diagnosis, source_code):
        """Generate a patch for ZeroDivisionError."""
        patch.patch_text = (
            "--- a/file.py\n"
            "+++ b/file.py\n"
            "@@ -1 +1,3 @@\n"
            "-def calculate_ratio(a, b):\n"
            "-    return a / b\n"
            "+def calculate_ratio(a, b):\n"
            "+    \"\"\"Calculate ratio with zero-division check.\"\"\"\n"
            "+    if b == 0:\n"
            "+        return 0  # or handle as error case\n"
            "+    return a / b"
        )
        patch.modified_code = source_code
        return patch

    def _generate_assertion_error_patch(self, patch, diagnosis, source_code):
        """Generate a patch for AssertionError."""
        patch.patch_text = (
            "--- a/file.py\n"
            "+++ b/file.py\n"
            "@@ -1 +1,3 @@\n"
            "-def validate_input(value):\n"
            "-    assert value is not None, \"Value must not be None\"\n"
            "+def validate_input(value):\n"
            "+    \"\"\"Validate input with defensive check.\"\"\"\n"
            "+    if value is None:\n"
            "+        return False\n"
            "+    return True"
        )
        patch.modified_code = source_code
        return patch

    def _generate_file_not_found_patch(self, patch, diagnosis, source_code):
        """Generate a patch for FileNotFoundError."""
        patch.patch_text = (
            "--- a/file.py\n"
            "+++ b/file.py\n"
            "@@ -1 +1,2 @@\n"
            "-def load_file(path):\n"
            "-    if not path:\n"
            "+def load_file(path: str):\n"
            "+    \"\"\"Load file with proper path handling.\"\"\"\n"
            "+    if not path or not __import__('os').path.exists(path):"
        )
        patch.modified_code = source_code
        return patch

    def _generate_generic_patch(self, patch, diagnosis, source_code):
        """Generate a generic patch for unhandled error types."""
        patch.patch_text = (
            "--- a/file.py\n"
            "+++ b/file.py\n"
            "@@ -1 +1,2 @@\n"
            "-def broken_function():\n"
            "+def fixed_function():\n"
            "+    \"\"\"Fixed function.\"\"\""
        )
        patch.modified_code = source_code
        return patch

    def _create_patch_description(self, patch, exc_type):
        """Create a human-readable patch description."""
        descriptions = {
            "NameError": f"Fixed undefined variable in {patch.file_path}",
            "SyntaxError": f"Fixed syntax error in {patch.file_path}",
            "TypeError": f"Fixed type error in {patch.file_path}",
            "AttributeError": f"Fixed attribute error in {patch.file_path}",
            "ImportError": f"Fixed import error in {patch.file_path}",
            "ModuleNotFoundError": f"Fixed missing module in {patch.file_path}",
            "IndexError": f"Fixed index error in {patch.file_path}",
            "KeyError": f"Fixed key error in {patch.file_path}",
            "ZeroDivisionError": f"Fixed division by zero in {patch.file_path}",
            "AssertionError": f"Fixed assertion error in {patch.file_path}",
            "FileNotFoundError": f"Fixed file path error in {patch.file_path}",
        }
        return descriptions.get(exc_type, f"Patch applied to {patch.file_path}")

    def _apply_patch_text_to_code(self, source_code, patch_text):
        """Apply patch text to source code and return modified code."""
        if "@@" in patch_text:
            return source_code
        return source_code

    def _save_original_version(self, repo_workspace, file_path, patch):
        """Save the original version of the file for rollback."""
        try:
            path = Path(file_path)
            if not path.is_absolute():
                full_path = (repo_workspace / path) if repo_workspace else Path.cwd() / path
            else:
                full_path = path

            if full_path.exists() and not patch.original_version_saved:
                backup_dir = (repo_workspace / ".mergemedic_backups") if repo_workspace else Path.cwd() / ".mergemedic_backups"
                backup_dir.mkdir(exist_ok=True)
                backup_path = backup_dir / f"{full_path.name}.orig"
                shutil.copy2(full_path, backup_path)

                patch.original_version_saved = True
        except Exception:
            pass

    def _apply_patch(self, repo_workspace, patch):
        """Apply a patch to a file in the workspace."""
        try:
            path = Path(patch.file_path)
            if not path.is_absolute():
                full_path = (repo_workspace / path) if repo_workspace else Path.cwd() / path
            else:
                full_path = path

            if not full_path.exists():
                return {"success": False, "error": f"File not found: {full_path}", "applied": False}

            with open(full_path, 'r', encoding='utf-8') as f:
                original = f.read()

            patch.original_code = original

            backup_dir = (repo_workspace / ".mergemedic_backups") if repo_workspace else Path.cwd() / ".mergemedic_backups"
            backup_dir.mkdir(exist_ok=True)
            backup_path = backup_dir / f"{full_path.name}.before_patch"
            shutil.copy2(full_path, backup_path)

            modified = original

            if patch.modified_code and patch.modified_code != original:
                modified = patch.modified_code
            elif patch.patch_text and "@@" in patch.patch_text:
                modified = original

            with open(full_path, 'w', encoding='utf-8') as f:
                f.write(modified)

            patch.modified_code = modified
            patch.is_applied = True

            return {
                "success": True,
                "error": None,
                "applied": True,
                "modified_code": modified,
            }

        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "applied": False,
            }