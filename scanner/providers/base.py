"""Abstract base class for source-control providers."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional


@dataclass
class RepoInfo:
    """Lightweight repo descriptor returned by providers."""
    name: str
    provider: str           # azuredevops | github
    project: str = ""       # ADO project name
    repo_id: str = ""
    default_branch: str = "main"
    url: str = ""
    is_fork: bool = False
    is_archived: bool = False
    size_kb: int = 0


@dataclass
class FileItem:
    """Single file in a repo tree."""
    path: str
    is_folder: bool = False
    size: int = 0


class BaseProvider(ABC):
    """Interface every SCM provider must implement."""

    @abstractmethod
    async def open(self):
        """Initialise HTTP session / auth tokens."""

    @abstractmethod
    async def close(self):
        """Tear down session."""

    @abstractmethod
    async def list_repositories(self) -> list[RepoInfo]:
        """Return all repos the scanner should process."""

    @abstractmethod
    async def get_file_tree(self, repo: RepoInfo) -> list[FileItem]:
        """Return flat list of every file path in the repo."""

    @abstractmethod
    async def get_file_content(self, repo: RepoInfo, path: str) -> Optional[str]:
        """Return UTF-8 text content of a single file, or None on failure."""

    # ── context-manager helpers ──────────────────────────────

    async def __aenter__(self):
        await self.open()
        return self

    async def __aexit__(self, *exc):
        await self.close()
