"""
MergeMedic AI - Git Manager

Handles local Git operations including:
- Repository cloning
- Branch management
- Commit generation
- Patch application
- Rollback support

Uses GitPython for robust Git operations with fallbacks to Git CLI.
"""

import json
import logging
import subprocess
from typing import Any, Dict, List, Optional, Tuple
from pathlib import Path

try:
    import git
    GITPYTHON_AVAILABLE = True
except ImportError:
    GITPYTHON_AVAILABLE = False
    logger = logging.getLogger(__name__)


class GitManager:
    """Manager for local Git operations."""
    
    def __init__(self, repo_workspace: Path):
        self.repo_workspace = Path(repo_workspace)
        self.repo = None
        self._init_repo()
    
    def _init_repo(self) -> None:
        """Initialize or open a Git repository."""
        if self.repo_workspace.exists():
            try:
                self.repo = git.Repo(str(self.repo_workspace))
                if not self.repo.bare:
                    logger.info(f"Opened existing repository at {self.repo_workspace}")
                else:
                    self.repo = None
            except (git.InvalidGitRepository, git.NoSuchPathError):
                self.repo = None
        
        if not self.repo:
            # Initialize a new repo
            self.repo = git.Repo.init(str(self.repo_workspace))
            logger.info(f"Initialized new repository at {self.repo_workspace}")
    
    def get_current_branch(self) -> Optional[str]:
        """Get the current branch name."""
        if self.repo:
            return self.repo.head.ref.name
        return None
    
    def list_branches(self) -> List[str]:
        """List all local branches."""
        if not self.repo:
            return []
        return [branch.name for branch in self.repo.branches]
    
    def create_branch(self, branch_name: str, from_branch: Optional[str] = None) -> bool:
        """Create a new branch."""
        try:
            if from_branch:
                # Create from a specific branch
                src = self.repo.heads.get(from_branch) or self.repo.get_branch(from_branch)
                self.repo.git.checkout('-b', branch_name, f'remotes/origin/{from_branch}' if False else from_branch)
            else:
                self.repo.git.checkout('-b', branch_name)
            logger.info(f"Created branch {branch_name}")
            return True
        except git.GitCommandError as e:
            logger.error(f"Failed to create branch: {str(e)}")
            return False
    
    def checkout_branch(self, branch_name: str) -> bool:
        """Check out an existing branch."""
        try:
            self.repo.git.checkout(branch_name)
            logger.info(f"Checked out branch {branch_name}")
            return True
        except git.GitCommandError as e:
            logger.error(f"Failed to check out branch: {str(e)}")
            return False
    
    def save_file(self, file_path: Path, content: str, commit_msg: str) -> bool:
        """Save a file with content and commit."""
        try:
            absolute_path = self.repo_workspace / file_path if not file_path.is_absolute() else file_path
            absolute_path.parent.mkdir(parents=True, exist_ok=True)
            
            with open(absolute_path, 'w', encoding='utf-8') as f:
                f.write(content)
            
            # Add and commit
            self.repo.git.add(str(absolute_path))
            self.repo.index.commit(commit_msg)
            
            logger.info(f"Saved and committed {file_path}")
            return True
        except Exception as e:
            logger.error(f"Failed to save file: {str(e)}")
            return False
    
    def get_diff(self, source_branch: str, target_branch: str) -> Optional[str]:
        """Get diff between two branches."""
        try:
            self.repo.git.checkout(target_branch)
            diff_output = self.repo.git.diff(source_branch)
            # Check out the original branch again
            self.repo.git.checkout(target_branch)
            return diff_output
        except Exception as e:
            logger.error(f"Failed to get diff: {str(e)}")
            return None
    
    def rollback(self, backup_name: str = ".mergemedic_backups") -> bool:
        """Rollback to the last backup."""
        try:
            backup_dir = self.repo_workspace / backup_name
            if backup_dir.exists():
                # Find the most recent backup
                backup_files = list(backup_dir.glob("*.orig"))
                if backup_files:
                    latest_backup = max(backup_files, key=lambda f: f.stat().st_mtime)
                    # Restore from backup
                    target_file = self.repo.working_tree_dir / latest_backup.name.replace('.orig', '')
                    if target_file.exists():
                        shutil.copy2(latest_backup, target_file)
                        logger.info(f"Rolled back to {latest_backup}")
                        return True
            return False
        except Exception as e:
            logger.error(f"Failed to rollback: {str(e)}")
            return False
    
    def get_file_content(self, file_path: str) -> Optional[str]:
        """Get the content of a file."""
        try:
            absolute_path = self.repo_workspace / file_path if not file_path.startswith('/') else Path(file_path)
            if absolute_path.exists():
                with open(absolute_path, 'r', encoding='utf-8') as f:
                    return f.read()
            return None
        except Exception as e:
            logger.error(f"Failed to get file content: {str(e)}")
            return None
    
    def commit_changes(self, commit_msg: str) -> bool:
        """Commit all changes."""
        try:
            self.repo.git.add(A=True)
            self.repo.index.commit(commit_msg)
            logger.info(f"Committed changes: {commit_msg}")
            return True
        except Exception as e:
            logger.error(f"Failed to commit: {str(e)}")
            return False