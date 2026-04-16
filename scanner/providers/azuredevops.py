"""Azure DevOps provider – lists repos and fetches files via REST API."""

import asyncio
import base64
import logging
from typing import Optional
from urllib.parse import quote

import aiohttp

from ..config import AzureDevOpsConfig, ScanConfig
from .base import BaseProvider, FileItem, RepoInfo

log = logging.getLogger(__name__)

# Azure DevOps resource ID used to get an AAD token
_AZDO_RESOURCE = "499b84ac-1321-427f-aa17-267ca6975798"
_API_VERSION = "7.0"


class AzureDevOpsProvider(BaseProvider):

    def __init__(self, scan_cfg: ScanConfig):
        self._cfg = scan_cfg.azdo
        self._scan = scan_cfg
        self._session: Optional[aiohttp.ClientSession] = None
        self._org_url = self._cfg.org_url.rstrip("/")

    # ── lifecycle ────────────────────────────────────────────

    async def open(self):
        headers = await self._build_auth_header()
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

    async def _build_auth_header(self) -> dict:
        if self._cfg.auth_mode == "pat":
            if not self._cfg.pat:
                raise ValueError("AZDO_PAT must be set when auth_mode=pat")
            b64 = base64.b64encode(f":{self._cfg.pat}".encode()).decode()
            return {"Authorization": f"Basic {b64}"}

        # service_principal – use DefaultAzureCredential
        from azure.identity.aio import DefaultAzureCredential
        cred = DefaultAzureCredential()
        token = await cred.get_token(f"{_AZDO_RESOURCE}/.default")
        await cred.close()
        return {"Authorization": f"Bearer {token.token}"}

    # ── API helpers ──────────────────────────────────────────

    async def _get_json(self, url: str, params: dict | None = None):
        params = params or {}
        params.setdefault("api-version", _API_VERSION)
        for attempt in range(3):
            try:
                async with self._session.get(url, params=params) as resp:
                    if resp.status == 429:
                        retry_after = int(resp.headers.get("Retry-After", 5))
                        log.warning("ADO rate-limited, waiting %ds", retry_after)
                        await asyncio.sleep(retry_after)
                        continue
                    resp.raise_for_status()
                    return await resp.json()
            except aiohttp.ClientResponseError as exc:
                if attempt == 2:
                    raise
                log.warning("ADO request failed (%s), retrying…", exc.status)
                await asyncio.sleep(2 ** attempt)

    async def _get_text(self, url: str, params: dict | None = None) -> Optional[str]:
        params = params or {}
        params.setdefault("api-version", _API_VERSION)
        try:
            async with self._session.get(url, params=params) as resp:
                if resp.status != 200:
                    return None
                return await resp.text()
        except Exception:
            return None

    # ── public interface ─────────────────────────────────────

    async def list_repositories(self) -> list[RepoInfo]:
        projects = await self._list_projects()
        repos: list[RepoInfo] = []
        tasks = [self._list_project_repos(p) for p in projects]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        for project, result in zip(projects, results):
            if isinstance(result, Exception):
                log.error("Failed to list repos for project %s: %s", project, result)
                continue
            repos.extend(result)
        log.info("Azure DevOps: found %d repositories across %d projects",
                 len(repos), len(projects))
        return repos

    async def get_file_tree(self, repo: RepoInfo) -> list[FileItem]:
        repo_ref = repo.repo_id or repo.name
        url = (
            f"{self._org_url}/{quote(repo.project, safe='')}/_apis/git"
            f"/repositories/{quote(repo_ref, safe='')}/items"
        )
        try:
            data = await self._get_json(url, {"recursionLevel": "Full"})
        except Exception as exc:
            log.warning("Cannot get tree for %s/%s: %s", repo.project, repo.name, exc)
            return []
        items: list[FileItem] = []
        for entry in data.get("value", []):
            items.append(FileItem(
                path=entry.get("path", ""),
                is_folder=entry.get("isFolder", False),
                size=entry.get("size", 0) if not entry.get("isFolder") else 0,
            ))
        return items

    async def get_file_content(self, repo: RepoInfo, path: str) -> Optional[str]:
        repo_ref = repo.repo_id or repo.name
        url = (
            f"{self._org_url}/{quote(repo.project, safe='')}/_apis/git"
            f"/repositories/{quote(repo_ref, safe='')}/items"
        )
        return await self._get_text(url, {"path": path})

    # ── internal ─────────────────────────────────────────────

    async def _list_projects(self) -> list[str]:
        """Return project names, optionally filtered."""
        url = f"{self._org_url}/_apis/projects"
        data = await self._get_json(url, {"$top": "1000"})
        names = [p["name"] for p in data.get("value", [])]

        if self._scan.projects_filter:
            allowed = {n.lower() for n in self._scan.projects_filter}
            names = [n for n in names if n.lower() in allowed]
        return names

    async def _list_project_repos(self, project: str) -> list[RepoInfo]:
        url = f"{self._org_url}/{project}/_apis/git/repositories"
        data = await self._get_json(url)
        repos: list[RepoInfo] = []
        for r in data.get("value", []):
            if r.get("isDisabled"):
                continue
            is_fork = bool(r.get("isFork", False))
            if is_fork and not self._scan.include_forks:
                continue

            name = r.get("name", "")
            if self._scan.repos_filter:
                if name.lower() not in {n.lower() for n in self._scan.repos_filter}:
                    continue
            if self._scan.exclude_repos:
                if name.lower() in {n.lower() for n in self._scan.exclude_repos}:
                    continue

            branch = (r.get("defaultBranch") or "refs/heads/main")
            branch = branch.replace("refs/heads/", "")

            repos.append(RepoInfo(
                name=name,
                provider="azuredevops",
                project=project,
                repo_id=r.get("id", ""),
                default_branch=branch,
                url=r.get("webUrl", ""),
                is_fork=is_fork,
                size_kb=r.get("size", 0),
            ))
        return repos
