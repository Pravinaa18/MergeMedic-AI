"""
MergeMedic AI - GitHub Client

Handles GitHub repository integration including:
- Repository connection using access tokens
- Repository selection and branch inspection
- CI workflow failure information retrieval
- Failed workflow log retrieval
- Branch creation in authorized working repositories
- Commit generation
- Pull request preparation
- Pull request creation after explicit approval

Security requirements:
- Use least-privilege access
- Never expose tokens in frontend code
- Store credentials outside source control
- Redact credentials from logs
- Do not automatically merge
- Do not automatically deploy
- Require explicit human approval before external write operations
"""

import base64
import json
import logging
from typing import Any, Dict, List, Optional, Tuple
from getpass import getpass

import httpx
from fastapi import HTTPException

logger = logging.getLogger(__name__)


class GitHubClient:
    """GitHub API client for repository and workflow operations."""
    
    def __init__(self, token: str = ""):
        self.token = token
        self.base_url = "https://api.github.com"
        self.headers = {
            "Authorization": f"token {token}",
            "Accept": "application/vnd.github.v3+json",
            "User-Agent": "MergeMedic-AI",
        }
        self.client = httpx.Client(
            base_url=self.base_url,
            headers=self.headers,
            timeout=30.0,
        )
    
    def _request(self, method: str, endpoint: str, **kwargs) -> Any:
        """Make an authenticated request to the GitHub API."""
        url = f"{self.base_url}{endpoint}"
        try:
            response = self.client.request(method, url, **kwargs)
            # Redact token from logs
            logger.info(f"GitHub API {method} {endpoint} -> {response.status_code}")
            
            if response.status_code == 401:
                raise HTTPException(status_code=401, detail="Invalid GitHub token")
            
            if response.status_code == 403:
                raise HTTPException(status_code=403, detail="GitHub API forbidden - check token permissions")
            
            if response.status_code == 404:
                return None
            
            response.raise_for_status()
            return response.json()
        except httpx.HTTPError as e:
            logger.error(f"GitHub API error: {str(e)}")
            raise HTTPException(status_code=500, detail=f"GitHub API error: {str(e)}")
    
    def get_user_info(self) -> Dict[str, Any]:
        """Get authenticated user information."""
        return self._request("GET", "/user")
    
    def list_repositories(self, limit: int = 100) -> List[Dict[str, Any]]:
        """List repositories accessible to the authenticated user."""
        return self._request("GET", "/user/repos", params={"per_page": limit, "affiliation": "collaborator"})
    
    def list_user_repos(self, limit: int = 100) -> List[Dict[str, Any]]:
        """List user repositories."""
        return self._request("GET", "/repos", params={"per_page": limit})
    
    def get_repository(self, owner: str, repo: str) -> Dict[str, Any]:
        """Get repository details."""
        return self._request("GET", f"/repos/{owner}/{repo}")
    
    def list_branches(self, owner: str, repo: str) -> List[Dict[str, Any]]:
        """List branches for a repository."""
        return self._request("GET", f"/repos/{owner}/{repo}/branches")
    
    def get_workflow_runs(self, owner: str, repo: str, 
                         branch: Optional[str] = None,
                         status: Optional[str] = None) -> List[Dict[str, Any]]:
        """Get workflow runs for a repository."""
        params = {}
        if branch:
            params["ref"] = branch
        if status:
            params["status"] = status
        return self._request("GET", f"/repos/{owner}/{repo}/workflow/runs", params=params)
    
    def get_workflow_run(self, owner: str, repo: str, run_id: int) -> Dict[str, Any]:
        """Get a specific workflow run."""
        return self._request("GET", f"/repos/{owner}/{repo}/actions/runs/{run_id}")
    
    def get_workflow_log(self, owner: str, repo: str, run_id: int) -> str:
        """Get workflow run log output."""
        run = self.get_workflow_run(owner, repo, run_id)
        if run and "logs_url" in run:
            # Fetch the actual log
            logs_response = self.client.get(
                run["logs_url"],
                headers=self.headers,
            )
            if logs_response.status_code == 200:
                # The logs are base64-encoded in the JSON response
                logs_data = logs_response.json()
                if "content" in logs_data:
                    return base64.b64decode(logs_data["content"]).decode("utf-8", errors="replace")
                return logs_data.get("text", "")
        return ""
    
    def create_branch(self, owner: str, repo: str, 
                      from_branch: str, new_branch: str) -> Dict[str, Any]:
        """Create a new branch from an existing branch."""
        payload = {"ref": new_branch, "sha": self._get_branch_sha(owner, repo, from_branch)}
        return self._request("PUT", f"/repos/{owner}/{repo}/git/refs/{new_branch}", json=payload)
    
    def _get_branch_sha(self, owner: str, repo: str, branch: str) -> str:
        """Get the SHA of a branch."""
        branch_ref = self._request("GET", f"/repos/{owner}/{repo}/git/refs/heads/{branch}")
        if branch_ref:
            return branch_ref.get("object", {}).get("sha", "")
        return ""
    
    def create_pull_request(self, owner: str, repo: str, 
                           title: str, body: str,
                           head_branch: str, base_branch: str = "main") -> Dict[str, Any]:
        """Create a pull request."""
        payload = {
            "title": title,
            "body": body,
            "head": head_branch,
            "base": base_branch,
        }
        return self._request("POST", f"/repos/{owner}/{repo}/pulls", json=payload)
    
    def list_pull_requests(self, owner: str, repo: str, 
                          state: str = "open") -> List[Dict[str, Any]]:
        """List pull requests."""
        return self._request("GET", f"/repos/{owner}/{repo}/pulls", params={"state": state, "per_page": 30})
    
    def get_pull_request(self, owner: str, repo: str, pr_number: int) -> Dict[str, Any]:
        """Get a specific pull request."""
        return self._request("GET", f"/repos/{owner}/{repo}/pulls/{pr_number}")
    
    def __del__(self):
        """Clean up HTTP client."""
        if hasattr(self, 'client') and self.client:
            self.client.close()