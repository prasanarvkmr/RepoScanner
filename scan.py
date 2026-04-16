#!/usr/bin/env python3
"""
Enterprise Instrumentation Assessment Scanner
──────────────────────────────────────────────
Scans Azure DevOps + GitHub repositories at scale to assess
observability instrumentation coverage, detect anti-patterns,
identify gaps, and produce scored Excel + HTML reports.

Auth:
  • Service principal  – set AZURE_TENANT_ID / AZURE_CLIENT_ID /
                         AZURE_CLIENT_SECRET (or use Managed Identity)
  • Local dev (ADO)    – set AZDO_AUTH_MODE=pat  AZDO_PAT=<token>
  • Local dev (GitHub) – set GITHUB_TOKEN=<token>

Usage:
  python scan.py --provider azuredevops --output report
  python scan.py --provider github --output report
  python scan.py --provider all --output report
"""

import argparse
import asyncio
import csv
import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

from scanner.config import ScanConfig, load_config_from_env
from scanner.analyzers.engine import analyze_repo
from scanner.providers.base import RepoInfo
from scanner.providers.azuredevops import AzureDevOpsProvider
from scanner.providers.github import GitHubProvider
from scanner.providers.local import LocalProvider
from scanner.reporters.excel_reporter import generate_excel
from scanner.reporters.html_reporter import generate_html

try:
    from tqdm.asyncio import tqdm as atqdm
    HAS_TQDM = True
except ImportError:
    HAS_TQDM = False


def build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Enterprise Instrumentation Assessment Scanner",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    p.add_argument(
        "--provider",
        choices=["azuredevops", "github", "all"],
        help="Which SCM provider(s) to scan (not required when using --csv)",
    )
    p.add_argument("--csv", dest="csv_file",
                   help="Path to CSV file with repo list (columns: provider,org,project,repo_name,branch)")
    p.add_argument("--output", default="instrumentation_report",
                   help="Output file prefix (generates .xlsx + .html)")
    p.add_argument("--org", help="Override org URL (ADO) or org name (GitHub)")
    p.add_argument("--projects", help="Comma-separated ADO project names to scan")
    p.add_argument("--repos", help="Comma-separated repo names to scan")
    p.add_argument("--exclude-repos", help="Comma-separated repo names to skip")
    p.add_argument("--max-files", type=int, default=200,
                   help="Max files to analyse per repo (default 200)")
    p.add_argument("--concurrency", type=int, default=10,
                   help="Concurrent repo scans (default 10)")
    p.add_argument("--clone", action="store_true",
                   help="Clone repos to temp dir before scanning (instead of API-only)")
    p.add_argument("--include-forks", action="store_true")
    p.add_argument("--include-archived", action="store_true")
    p.add_argument("--verbose", "-v", action="store_true")
    return p


def load_repos_from_csv(csv_path: str) -> list[RepoInfo]:
    """Parse a CSV file into RepoInfo objects.

    Expected columns: provider, org, project, repo_name, branch
    - provider:  azuredevops | github
    - org:       ADO org URL or GitHub org name
    - project:   ADO project name (blank for GitHub)
    - repo_name: repository name
    - branch:    default branch (defaults to 'main' if blank)
    """
    repos: list[RepoInfo] = []
    path = os.path.abspath(csv_path)
    if not os.path.isfile(path):
        raise FileNotFoundError(f"CSV file not found: {path}")

    with open(path, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)

        # Validate headers
        required = {"provider", "org", "repo_name"}
        if not required.issubset(set(reader.fieldnames or [])):
            raise ValueError(
                f"CSV must have columns: provider, org, project, repo_name, branch. "
                f"Found: {reader.fieldnames}"
            )

        for row_num, row in enumerate(reader, start=2):
            provider = row.get("provider", "").strip().lower()
            org = row.get("org", "").strip()
            project = row.get("project", "").strip()
            repo_name = row.get("repo_name", "").strip()
            branch = row.get("branch", "").strip() or "main"

            if not provider or not org or not repo_name:
                logging.getLogger("scan").warning(
                    "Skipping CSV row %d: missing provider/org/repo_name", row_num
                )
                continue

            if provider not in ("azuredevops", "github"):
                logging.getLogger("scan").warning(
                    "Skipping CSV row %d: unknown provider '%s'", row_num, provider
                )
                continue

            # Reject values containing path traversal or control characters
            _dangerous = re.compile(r'[\.]{2}|[\x00-\x1f<>|;&]')
            if _dangerous.search(repo_name) or _dangerous.search(project) or _dangerous.search(org):
                logging.getLogger("scan").warning(
                    "Skipping CSV row %d: suspicious characters in field values", row_num
                )
                continue

            repos.append(RepoInfo(
                name=repo_name,
                provider=provider,
                project=project if provider == "azuredevops" else org,
                default_branch=branch,
                url=(
                    f"{org.rstrip('/')}/{project}/_git/{repo_name}"
                    if provider == "azuredevops"
                    else f"https://github.com/{org}/{repo_name}"
                ),
            ))

    return repos


def apply_args(cfg: ScanConfig, args) -> ScanConfig:
    """Overlay CLI args on top of env-var config."""
    if args.csv_file:
        # CSV mode: providers determined from CSV rows
        cfg.providers = []
    elif args.provider == "all":
        cfg.providers = ["azuredevops", "github"]
    elif args.provider:
        cfg.providers = [args.provider]
    else:
        cfg.providers = []

    if args.org:
        if "azuredevops" in cfg.providers:
            cfg.azdo.org_url = args.org
        if "github" in cfg.providers:
            cfg.github.org = args.org

    cfg.output_prefix = args.output
    cfg.max_files_per_repo = args.max_files
    cfg.concurrency = args.concurrency
    cfg.include_forks = args.include_forks
    cfg.include_archived = args.include_archived
    cfg.clone_mode = args.clone
    cfg.verbose = args.verbose

    if args.projects:
        cfg.projects_filter = [p.strip() for p in args.projects.split(",")]
    if args.repos:
        cfg.repos_filter = [r.strip() for r in args.repos.split(",")]
    if args.exclude_repos:
        cfg.exclude_repos = [r.strip() for r in args.exclude_repos.split(",")]

    return cfg


async def _clone_and_scan(api_provider, repo: RepoInfo, cfg: ScanConfig):
    """Clone a repo to a temp directory, scan with LocalProvider, then delete."""
    log = logging.getLogger("scan.clone")
    clone_url = _build_clone_url(api_provider, repo)
    if not clone_url:
        log.warning("Cannot determine clone URL for %s/%s — falling back to API mode",
                    repo.project, repo.name)
        return await analyze_repo(api_provider, repo,
                                  max_files=cfg.max_files_per_repo,
                                  concurrency=cfg.concurrency)

    tmp_dir = tempfile.mkdtemp(prefix=f"reposcan_{repo.name}_")
    try:
        log.info("Cloning %s → %s", repo.name, tmp_dir)
        proc = await asyncio.create_subprocess_exec(
            "git", "clone", "--depth", "1", "--single-branch",
            "--branch", repo.default_branch, clone_url, tmp_dir,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            env={**os.environ, "GIT_LFS_SKIP_SMUDGE": "1",
                 "GIT_TERMINAL_PROMPT": "0"},
        )
        _, stderr = await proc.communicate()
        if proc.returncode != 0:
            log.error("git clone failed for %s: %s", repo.name,
                      stderr.decode(errors="replace").strip())
            return await analyze_repo(api_provider, repo,
                                      max_files=cfg.max_files_per_repo,
                                      concurrency=cfg.concurrency)

        local = LocalProvider(tmp_dir)
        return await analyze_repo(local, repo,
                                  max_files=cfg.max_files_per_repo,
                                  concurrency=cfg.concurrency)
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        log.debug("Cleaned up %s", tmp_dir)


def _build_clone_url(api_provider, repo: RepoInfo) -> str | None:
    """Construct a git-clone-compatible URL from the repo info."""
    if repo.provider == "github":
        org = getattr(api_provider, '_cfg', None)
        org_name = org.org if org else repo.project
        return f"https://github.com/{org_name}/{repo.name}.git"

    if repo.provider == "azuredevops":
        org_url = getattr(api_provider, '_org_url', '')
        if org_url:
            return f"{org_url}/{repo.project}/_git/{repo.name}"

    return None


async def run_scan(cfg: ScanConfig, csv_repos: list[RepoInfo] | None = None):
    log = logging.getLogger("scan")

    # ── build providers ──────────────────────────────────────
    # Determine which provider types we actually need
    if csv_repos:
        needed = {r.provider for r in csv_repos}
    else:
        needed = set(cfg.providers)

    providers: dict[str, AzureDevOpsProvider | GitHubProvider] = {}
    if "azuredevops" in needed:
        if not cfg.azdo.org_url:
            log.error("AZDO_ORG_URL not set. Skipping Azure DevOps repos.")
        else:
            providers["azuredevops"] = AzureDevOpsProvider(cfg)
    if "github" in needed:
        if not cfg.github.org and not csv_repos:
            log.error("GITHUB_ORG not set. Skipping GitHub repos.")
        else:
            providers["github"] = GitHubProvider(cfg)

    if not providers:
        log.error("No valid providers configured. Exiting.")
        return

    # Open all provider sessions
    for prov in providers.values():
        await prov.open()

    # ── discover / load repos ────────────────────────────────
    all_tasks: list[tuple] = []  # (provider_instance, repo)

    if csv_repos:
        # CSV-driven mode: repos already known, map to providers
        log.info("CSV mode: %d repositories loaded from file", len(csv_repos))
        for repo in csv_repos:
            prov = providers.get(repo.provider)
            if not prov:
                log.warning("No provider for %s – skipping %s", repo.provider, repo.name)
                continue
            all_tasks.append((prov, repo))
    else:
        # Auto-discovery mode
        for prov in providers.values():
            repos = await prov.list_repositories()
            for repo in repos:
                all_tasks.append((prov, repo))

    log.info("Total repositories to scan: %d", len(all_tasks))

    if not all_tasks:
        log.warning("No repositories found. Check CSV / org / project settings.")
        for prov in providers.values():
            await prov.close()
        return

    # ── scan repos concurrently ──────────────────────────────
    semaphore = asyncio.Semaphore(cfg.concurrency)
    results = []
    start = time.time()

    async def _scan_one(prov, repo):
        async with semaphore:
            if cfg.clone_mode:
                return await _clone_and_scan(prov, repo, cfg)
            return await analyze_repo(
                prov, repo,
                max_files=cfg.max_files_per_repo,
                concurrency=cfg.concurrency,
            )

    tasks = [_scan_one(p, r) for p, r in all_tasks]

    if HAS_TQDM:
        completed = []
        for coro in atqdm(asyncio.as_completed(tasks),
                          total=len(tasks), desc="Scanning repos"):
            result = await coro
            completed.append(result)
        results = completed
    else:
        done = 0
        for coro in asyncio.as_completed(tasks):
            result = await coro
            results.append(result)
            done += 1
            if done % 10 == 0 or done == len(tasks):
                log.info("Progress: %d/%d repos", done, len(tasks))

    elapsed = time.time() - start
    log.info("Scan completed in %.1f seconds", elapsed)

    # ── cleanup providers ────────────────────────────────────
    for prov in providers.values():
        await prov.close()

    # ── separate errors ──────────────────────────────────────
    valid = [r for r in results if not isinstance(r, Exception)]
    errors = [r for r in results if isinstance(r, Exception)]
    for e in errors:
        log.error("Repo scan exception: %s", e)

    if not valid:
        log.error("No successful scans. Check credentials and connectivity.")
        return

    # ── generate reports ─────────────────────────────────────
    xlsx_path = f"{cfg.output_prefix}.xlsx"
    html_path = f"{cfg.output_prefix}.html"

    generate_excel(valid, xlsx_path)
    generate_html(valid, html_path)

    # ── print summary ────────────────────────────────────────
    avg_health = sum(r.health_score for r in valid) / len(valid)
    avg_conf = sum(r.confidence.overall for r in valid) / len(valid)
    total_ap = sum(len(r.anti_patterns) for r in valid)
    total_gaps = sum(r.uninstrumented_boundaries for r in valid)

    print("\n" + "=" * 60)
    print("  INSTRUMENTATION ASSESSMENT COMPLETE")
    print("=" * 60)
    print(f"  Repos scanned     : {len(valid)}")
    print(f"  Scan errors       : {len(errors)}")
    print(f"  Avg health score  : {avg_health:.1f} / 100")
    print(f"  Avg confidence    : {avg_conf:.1f}%")
    print(f"  Anti-patterns     : {total_ap}")
    print(f"  Uninstr. boundaries: {total_gaps}")
    print(f"  Time              : {elapsed:.1f}s")
    print(f"  Excel report      : {xlsx_path}")
    print(f"  HTML report       : {html_path}")
    print("=" * 60)


def main():
    # Load .env file if present (best-effort, no dependency on python-dotenv)
    env_file = os.path.join(os.path.dirname(__file__), ".env")
    if os.path.exists(env_file):
        with open(env_file) as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    key, _, val = line.partition("=")
                    # Strip surrounding quotes to avoid injecting quoted values
                    val = val.strip().strip('"').strip("'")
                    os.environ.setdefault(key.strip(), val)

    parser = build_arg_parser()
    args = parser.parse_args()

    # Validate: must have either --csv or --provider
    if not args.csv_file and not args.provider:
        parser.error("Either --csv or --provider is required.")

    level = logging.DEBUG if args.verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s  %(levelname)-7s  %(name)s  %(message)s",
        datefmt="%H:%M:%S",
    )

    cfg = load_config_from_env()
    cfg = apply_args(cfg, args)

    # Load CSV repos if specified
    csv_repos = None
    if args.csv_file:
        csv_repos = load_repos_from_csv(args.csv_file)
        logging.getLogger("scan").info("Loaded %d repos from CSV: %s", len(csv_repos), args.csv_file)

        # Auto-configure provider org URLs from CSV data so auth works
        for repo in csv_repos:
            if repo.provider == "azuredevops" and not cfg.azdo.org_url:
                # Extract org URL from the repo URL
                cfg.azdo.org_url = repo.url.split("/_git/")[0].rsplit("/", 1)[0].rsplit("/", 1)[0]
            if repo.provider == "github" and not cfg.github.org:
                cfg.github.org = repo.project

    asyncio.run(run_scan(cfg, csv_repos))


if __name__ == "__main__":
    main()