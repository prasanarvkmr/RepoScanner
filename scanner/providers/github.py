"""GitHub provider – org-level repo listing + file access via REST API."""

import asyncio
import logging
from typing import Optional
from urllib.parse import quote

import aiohttp

from ..config import ScanConfig
from .base import BaseProvider, FileItem, RepoInfo

log = logging.getLogger(__name__)


class GitHubProvider(BaseProvider):

    def __init__(self, scan_cfg: ScanConfig):
        self._cfg = scan_cfg.github
        self._scan = scan_cfg
        self._session: Optional[aiohttp.ClientSession] = None
        self._base = self._cfg.base_url.rstrip("/")

    # ── lifecycle ────────────────────────────────────────────

    async def open(self):
        headers = self._build_auth_header()
        headers["Accept"] = "application/vnd.github+json"
        headers["X-GitHub-Api-Version"] = "2022-11-28"
        self._session = aiohttp.ClientSession(
            headers=headers,
            timeout=aiohttp.ClientTimeout(total=60),
            connector=aiohttp.TCPConnector(limit=self._scan.concurrency * 2),
        )

    async def close(self):
        if self._session:
            await self._session.close()
            self._session = None

    # ── auth ─────────────────────────────────────────────────

    def _build_auth_header(self) -> dict:
        if not self._cfg.token:
            raise ValueError("GITHUB_TOKEN must be set")
        return {"Authorization": f"token {self._cfg.token}"}

    # ── API helpers ──────────────────────────────────────────

    async def _get_json(self, url: str, params: dict | None = None):
        params = params or {}
        for attempt in range(3):
            try:
                async with self._session.get(url, params=params) as resp:
                    if resp.status == 403:
                        remaining = resp.headers.get("X-RateLimit-Remaining", "0")
                        if remaining == "0":
                            reset = int(resp.headers.get("X-RateLimit-Reset", "0"))
                            import time
                            wait = max(reset - int(time.time()), 1)
                            log.warning("GitHub rate-limited, waiting %ds", wait)
                            await asyncio.sleep(min(wait, 60))
                            continue
                    resp.raise_for_status()
                    return await resp.json()
            except aiohttp.ClientResponseError as exc:
                if attempt == 2:
                    raise
                log.warning("GitHub request failed (%s), retrying…", exc.status)
                await asyncio.sleep(2 ** attempt)

    async def _get_text(self, url: str) -> Optional[str]:
        try:
            async with self._session.get(
                url, headers={"Accept": "application/vnd.github.raw+json"}
            ) as resp:
                if resp.status != 200:
                    return None
                return await resp.text()
        except Exception:
            return None

    async def _paginate(self, url: str, params: dict | None = None) -> list:
        """Follow Link-header pagination and return combined results."""
        params = params or {}
        params.setdefault("per_page", "100")
        results: list = []
        next_url: Optional[str] = url
        while next_url:
            async with self._session.get(next_url, params=params) as resp:
                if resp.status == 403:
                    remaining = resp.headers.get("X-RateLimit-Remaining", "0")
                    if remaining == "0":
                        import time
                        reset = int(resp.headers.get("X-RateLimit-Reset", "0"))
                        wait = max(reset - int(time.time()), 1)
                        log.warning("GitHub rate-limited, waiting %ds", wait)
                        await asyncio.sleep(min(wait, 60))
                        continue
                resp.raise_for_status()
                results.extend(await resp.json())
            # parse Link header
            params = {}  # params only needed for first request
            link = resp.headers.get("Link", "")
            next_url = None
            for part in link.split(","):
                if 'rel="next"' in part:
                    next_url = part.split(";")[0].strip().strip("<>")
        return results

    # ── public interface ─────────────────────────────────────

    async def list_repositories(self) -> list[RepoInfo]:
        url = f"{self._base}/orgs/{quote(self._cfg.org, safe='')}/repos"
        raw = await self._paginate(url, {"type": "all"})
        repos: list[RepoInfo] = []
        for r in raw:
            is_fork = r.get("fork", False)
            is_archived = r.get("archived", False)

            if is_fork and not self._scan.include_forks:
                continue
            if is_archived and not self._scan.include_archived:
                continue

            name = r.get("name", "")
            if self._scan.repos_filter:
                if name.lower() not in {n.lower() for n in self._scan.repos_filter}:
                    continue
            if self._scan.exclude_repos:
                if name.lower() in {n.lower() for n in self._scan.exclude_repos}:
                    continue

            repos.append(RepoInfo(
                name=name,
                provider="github",
                project=self._cfg.org,
                repo_id=str(r.get("id", "")),
                default_branch=r.get("default_branch", "main"),
                url=r.get("html_url", ""),
                is_fork=is_fork,
                is_archived=is_archived,
                size_kb=r.get("size", 0),
            ))
        log.info("GitHub: found %d repositories in org %s", len(repos), self._cfg.org)
        return repos

    async def get_file_tree(self, repo: RepoInfo) -> list[FileItem]:
        url = (
            f"{self._base}/repos/{quote(self._cfg.org, safe='')}/{quote(repo.name, safe='')}"
            f"/git/trees/{quote(repo.default_branch, safe='')}"
        )
        try:
            data = await self._get_json(url, {"recursive": "true"})
        except Exception as exc:
            log.warning("Cannot get tree for %s: %s", repo.name, exc)
            return []

        items: list[FileItem] = []
        for entry in data.get("tree", []):
            items.append(FileItem(
                path="/" + entry.get("path", ""),
                is_folder=entry.get("type") == "tree",
                size=entry.get("size", 0) if entry.get("type") == "blob" else 0,
            ))
        return items

    async def get_file_content(self, repo: RepoInfo, path: str) -> Optional[str]:
        clean = path.lstrip("/")
        url = f"{self._base}/repos/{quote(self._cfg.org, safe='')}/{quote(repo.name, safe='')}/contents/{quote(clean, safe='/')}"
        return await self._get_text(url)
