"""Local filesystem provider – reads files from a cloned repo directory."""

import logging
import os
from typing import Optional

from .base import BaseProvider, FileItem, RepoInfo

log = logging.getLogger(__name__)


class LocalProvider(BaseProvider):
    """Provider that reads from a local directory instead of a REST API.

    Used in clone mode: the repo is cloned to disk first, then this
    provider serves file tree / content to the analysis engine.
    """

    def __init__(self, clone_dir: str):
        self._root = clone_dir

    async def open(self):
        pass  # no session needed

    async def close(self):
        pass  # nothing to tear down

    async def list_repositories(self) -> list[RepoInfo]:
        return []  # not used in clone mode — repos are already known

    async def get_file_tree(self, repo: RepoInfo) -> list[FileItem]:
        items: list[FileItem] = []
        for dirpath, dirnames, filenames in os.walk(self._root):
            # Skip .git directory
            if ".git" in dirnames:
                dirnames.remove(".git")

            rel_dir = os.path.relpath(dirpath, self._root).replace("\\", "/")
            if rel_dir == ".":
                rel_dir = ""

            for d in dirnames:
                folder_path = f"/{rel_dir}/{d}" if rel_dir else f"/{d}"
                items.append(FileItem(path=folder_path, is_folder=True, size=0))

            for f in filenames:
                file_path = f"/{rel_dir}/{f}" if rel_dir else f"/{f}"
                full = os.path.join(dirpath, f)
                try:
                    size = os.path.getsize(full)
                except OSError:
                    size = 0
                items.append(FileItem(path=file_path, is_folder=False, size=size))

        return items

    async def get_file_content(self, repo: RepoInfo, path: str) -> Optional[str]:
        clean = path.lstrip("/")
        full = os.path.join(self._root, clean)

        # Prevent path traversal outside clone root
        real = os.path.realpath(full)
        if not real.startswith(os.path.realpath(self._root)):
            log.warning("Path traversal blocked: %s", path)
            return None

        if not os.path.isfile(real):
            return None

        try:
            with open(real, encoding="utf-8", errors="replace") as fh:
                return fh.read()
        except Exception:
            return None
