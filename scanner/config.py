"""Configuration management - loads from env vars / CLI args."""

import os
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class AzureDevOpsConfig:
    org_url: str = ""
    auth_mode: str = "service_principal"  # service_principal | pat
    pat: str = ""


@dataclass
class GitHubConfig:
    org: str = ""
    auth_mode: str = "token"  # token
    token: str = ""
    base_url: str = "https://api.github.com"


@dataclass
class ScanConfig:
    providers: list = field(default_factory=list)  # ["azuredevops", "github"]
    azdo: AzureDevOpsConfig = field(default_factory=AzureDevOpsConfig)
    github: GitHubConfig = field(default_factory=GitHubConfig)
    max_files_per_repo: int = 200
    concurrency: int = 10
    include_archived: bool = False
    include_forks: bool = False
    output_prefix: str = "instrumentation_report"
    projects_filter: Optional[list] = None   # ADO: scan only these projects
    repos_filter: Optional[list] = None      # scan only these repos
    exclude_repos: Optional[list] = None     # skip these repos
    clone_mode: bool = False                  # True = git clone, False = API-only
    verbose: bool = False


def load_config_from_env() -> ScanConfig:
    """Load configuration from environment variables."""
    cfg = ScanConfig()

    # Azure DevOps
    cfg.azdo.org_url = os.getenv("AZDO_ORG_URL", "")
    cfg.azdo.auth_mode = os.getenv("AZDO_AUTH_MODE", "service_principal")
    cfg.azdo.pat = os.getenv("AZDO_PAT", "")

    # GitHub
    cfg.github.org = os.getenv("GITHUB_ORG", "")
    cfg.github.auth_mode = os.getenv("GITHUB_AUTH_MODE", "token")
    cfg.github.token = os.getenv("GITHUB_TOKEN", "")
    base = os.getenv("GITHUB_BASE_URL", "")
    cfg.github.base_url = base.rstrip("/") if base else "https://api.github.com"

    # Scan
    cfg.max_files_per_repo = int(os.getenv("SCAN_MAX_FILES_PER_REPO", "200"))
    cfg.concurrency = int(os.getenv("SCAN_CONCURRENCY", "10"))
    cfg.include_archived = os.getenv("SCAN_INCLUDE_ARCHIVED", "false").lower() == "true"
    cfg.include_forks = os.getenv("SCAN_INCLUDE_FORKS", "false").lower() == "true"

    return cfg
