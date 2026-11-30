"""
MergeMedic AI - Configuration

Environment configuration and settings.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# AI Provider Configuration
AI_PROVIDER = os.getenv("AI_PROVIDER", "mock")
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5-coder:3b")

# GitHub Configuration
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "")
GITHUB_API_URL = os.getenv("GITHUB_API_URL", "https://api.github.com")

# Database Configuration
# Use absolute path based on project root to avoid CWD issues
PROJECT_ROOT = Path(__file__).parent.parent
DATABASE_URL = os.getenv(
    "DATABASE_URL", 
    f"sqlite:///{PROJECT_ROOT / 'mergemedic.db'}"
)

# Execution Configuration
MAX_REPAIR_ATTEMPTS = int(os.getenv("MAX_REPAIR_ATTEMPTS", "2"))
EXECUTION_TIMEOUT_SECONDS = int(os.getenv("EXECUTION_TIMEOUT_SECONDS", "60"))
SANDBOX_ENABLED = os.getenv("SANDBOX_ENABLED", "true").lower() == "true"

# Security Configuration
ENABLE_PROMPT_INJECTION_DEFENSE = os.getenv("ENABLE_PROMPT_INJECTION_DEFENSE", "true").lower() == "true"

# Paths
BASE_DIR = Path(__file__).parent.parent
SAMPLE_PROJECTS_DIR = BASE_DIR / "sample_projects"
TRAP_PACK_DIR = BASE_DIR / "trap_pack"
REPORTS_DIR = BASE_DIR / "reports"


class Settings:
    """Configuration settings class."""
    
    def __init__(self):
        self.ai_provider = AI_PROVIDER
        self.ollama_base_url = OLLAMA_BASE_URL
        self.ollama_model = OLLAMA_MODEL
        self.github_token = GITHUB_TOKEN
        self.database_url = DATABASE_URL
        self.max_repair_attempts = MAX_REPAIR_ATTEMPTS
        self.execution_timeout_seconds = EXECUTION_TIMEOUT_SECONDS
        self.sandbox_enabled = SANDBOX_ENABLED
        self.enable_prompt_injection_defense = ENABLE_PROMPT_INJECTION_DEFENSE
        self.base_dir = BASE_DIR
        self.sample_projects_dir = SAMPLE_PROJECTS_DIR
        self.trap_pack_dir = TRAP_PACK_DIR
        self.reports_dir = REPORTS_DIR