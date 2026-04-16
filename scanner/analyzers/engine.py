"""
Analysis engine – orchestrates all assessment phases for a single repo.

Flow:
    1. Stack detection        (from file tree + manifest contents)
    2. Dependency analysis    (observability libs in manifests)
    3. Code pattern analysis  (instrumentation, boundaries, anti-patterns)
    4. Config / sink analysis (where telemetry goes)
    5. Score computation
"""

import asyncio
import fnmatch
import logging
import os
import re
from typing import Optional

from ..models import (
    AntiPatternFinding,
    BoundaryPoint,
    ConfidenceScore,
    InstrumentationFinding,
    ObservabilityDependency,
    RepoScanResult,
    SinkFinding,
)
from ..providers.base import BaseProvider, FileItem, RepoInfo
from . import patterns as P

log = logging.getLogger(__name__)


# =====================================================================
# Public entry point
# =====================================================================


async def analyze_repo(
    provider: BaseProvider,
    repo: RepoInfo,
    max_files: int = 200,
    concurrency: int = 10,
) -> RepoScanResult:
    """Run the full instrumentation assessment on a single repository."""
    result = RepoScanResult(
        repo_name=repo.name,
        provider=repo.provider,
        project_name=repo.project,
        repo_url=repo.url,
    )

    try:
        # Phase 1 — file tree
        tree = await provider.get_file_tree(repo)
        if not tree:
            result.scan_error = "Empty or inaccessible repository"
            result.confidence = ConfidenceScore(0, 0, 0, 0)
            result.confidence.compute()
            return result

        files = [f for f in tree if not f.is_folder]
        result.total_files = len(files)

        # Phase 2 — stack detection (from tree)
        languages, ecosystems = _detect_stack(files)
        result.languages = sorted(languages)

        # Phase 3 — decide which files to fetch
        to_fetch = _prioritise_files(files, max_files)
        result.files_analyzed = len(to_fetch)

        # Phase 4 — fetch file contents (concurrent, bounded)
        contents = await _fetch_contents(provider, repo, to_fetch, concurrency)

        # Phase 5 — dependency analysis (manifests)
        deps, frameworks = _analyse_dependencies(contents, ecosystems)
        result.observability_deps = deps
        result.frameworks = sorted(frameworks)

        # Phase 6 — code pattern analysis
        for path, text in contents.items():
            lang = _lang_for_path(path)
            if not lang:
                continue

            # 6a — instrumentation findings
            result.instrumentation_findings.extend(
                _find_instrumentation(path, text, lang)
            )

            # 6b — boundary detection
            result.boundary_points.extend(
                _find_boundaries(path, text, lang)
            )

            # 6c — anti-pattern detection (skip test files)
            if not _is_test_file(path):
                result.anti_patterns.extend(
                    _find_anti_patterns(path, text, lang)
                )

        # Phase 7 — config / sink analysis
        for path, text in contents.items():
            result.sinks.extend(_find_sinks(path, text))

        # Phase 8 — mark boundaries as instrumented or not
        _mark_boundary_instrumentation(result)

        # Phase 9 — compute scores
        result.compute_scores()

    except Exception as exc:
        log.error("Error scanning %s/%s: %s", repo.project, repo.name, exc, exc_info=True)
        result.scan_error = str(exc)

    return result


# =====================================================================
# Phase 2 — stack detection
# =====================================================================


def _detect_stack(files: list[FileItem]) -> tuple[set[str], set[str]]:
    languages: set[str] = set()
    ecosystems: set[str] = set()

    for f in files:
        basename = os.path.basename(f.path)
        ext = os.path.splitext(f.path)[1].lower()

        # Check exact filename match
        if basename in P.STACK_INDICATORS:
            info = P.STACK_INDICATORS[basename]
            languages.update(info["languages"])
            ecosystems.add(info["ecosystem"])

        # Check wildcard patterns (*.csproj etc.)
        for pattern, info in P.STACK_INDICATORS.items():
            if "*" in pattern and fnmatch.fnmatch(basename, pattern):
                languages.update(info["languages"])
                ecosystems.add(info["ecosystem"])

        # Extension-based language detection
        if ext in P.LANGUAGE_EXTENSIONS:
            languages.add(P.LANGUAGE_EXTENSIONS[ext])

    return languages, ecosystems


# =====================================================================
# Phase 3 — file prioritisation
# =====================================================================


def _prioritise_files(files: list[FileItem], max_files: int) -> list[FileItem]:
    """Select the most valuable files to fetch, up to max_files."""
    manifests: list[FileItem] = []
    configs: list[FileItem] = []
    entry_points: list[FileItem] = []
    boundary_dir_files: list[FileItem] = []
    other_source: list[FileItem] = []

    for f in files:
        if f.is_folder:
            continue
        basename = os.path.basename(f.path)
        ext = os.path.splitext(f.path)[1].lower()
        lower_path = f.path.lower()

        if basename in P.MANIFEST_FILES or ext in P.MANIFEST_EXTENSIONS:
            manifests.append(f)
        elif basename in P.CONFIG_FILES or ext in P.CONFIG_EXTENSIONS:
            configs.append(f)
        elif basename.lower() in {n.lower() for n in P.ENTRY_POINT_FILES}:
            entry_points.append(f)
        elif any(seg in lower_path.split("/") for seg in P.PRIORITY_PATH_SEGMENTS):
            if ext in P.SOURCE_EXTENSIONS:
                boundary_dir_files.append(f)
        elif ext in P.SOURCE_EXTENSIONS:
            other_source.append(f)

    # Dockerfiles / k8s manifests also useful
    for f in files:
        basename = os.path.basename(f.path).lower()
        if basename.startswith("dockerfile") and f not in configs:
            configs.append(f)
        if basename in ("values.yaml", "chart.yaml", "helmfile.yaml"):
            configs.append(f)

    selected: list[FileItem] = []
    for bucket in [manifests, configs, entry_points, boundary_dir_files, other_source]:
        remaining = max_files - len(selected)
        if remaining <= 0:
            break
        selected.extend(bucket[:remaining])

    return selected


# =====================================================================
# Phase 4 — fetch file contents
# =====================================================================


async def _fetch_contents(
    provider: BaseProvider,
    repo: RepoInfo,
    files: list[FileItem],
    concurrency: int,
) -> dict[str, str]:
    """Fetch text content for the given files, skipping binary/large files."""
    sem = asyncio.Semaphore(concurrency)
    results: dict[str, str] = {}

    async def _fetch_one(f: FileItem):
        # Skip likely binary files
        ext = os.path.splitext(f.path)[1].lower()
        if ext in {".png", ".jpg", ".jpeg", ".gif", ".ico", ".woff", ".woff2",
                    ".ttf", ".eot", ".zip", ".tar", ".gz", ".jar", ".dll",
                    ".exe", ".bin", ".pdf", ".mp4", ".mp3", ".svg"}:
            return
        # Skip very large files (>500 KB)
        if f.size > 512_000:
            return
        async with sem:
            text = await provider.get_file_content(repo, f.path)
            if text is not None:
                results[f.path] = text

    await asyncio.gather(*[_fetch_one(f) for f in files], return_exceptions=True)
    return results


# =====================================================================
# Phase 5 — dependency analysis
# =====================================================================


def _analyse_dependencies(
    contents: dict[str, str],
    ecosystems: set[str],
) -> tuple[list[ObservabilityDependency], set[str]]:
    deps: list[ObservabilityDependency] = []
    frameworks: set[str] = set()

    for path, text in contents.items():
        basename = os.path.basename(path).lower()

        # Determine which ecosystem map to check
        eco_maps: list[str] = []
        if basename == "package.json":
            eco_maps.append("node")
        elif basename in ("pom.xml", "build.gradle", "build.gradle.kts"):
            eco_maps.append("maven")
        elif basename in ("requirements.txt", "pyproject.toml", "pipfile", "setup.py", "setup.cfg"):
            eco_maps.append("python")
        elif basename == "go.mod":
            eco_maps.append("go")
        elif basename.endswith(".csproj") or basename == "directory.build.props":
            eco_maps.append("dotnet")

        if not eco_maps:
            # Try from ecosystem set
            for e in ecosystems:
                if e in P.OBSERVABILITY_DEPS:
                    eco_maps.append(e)

        for eco in eco_maps:
            dep_map = P.OBSERVABILITY_DEPS.get(eco, {})
            for pkg, info in dep_map.items():
                if pkg.lower() in text.lower():
                    deps.append(ObservabilityDependency(
                        package_name=pkg,
                        category=info["category"],
                        framework=info["framework"],
                        tier=info["tier"],
                        source_file=path,
                    ))

            # Framework detection
            fw_map = P.FRAMEWORK_PATTERNS.get(eco, {})
            for fw_name, indicators in fw_map.items():
                for indicator in indicators:
                    if indicator.lower() in text.lower():
                        frameworks.add(fw_name)
                        break

    return deps, frameworks


# =====================================================================
# Phase 6a — instrumentation pattern matching
# =====================================================================


def _find_instrumentation(
    path: str, text: str, language: str
) -> list[InstrumentationFinding]:
    findings: list[InstrumentationFinding] = []
    patterns = P.INSTRUMENTATION_CODE_PATTERNS.get(language, {})
    lines = text.split("\n")

    for name, info in patterns.items():
        for regex_str in info["patterns"]:
            try:
                regex = re.compile(regex_str, re.IGNORECASE)
            except re.error:
                continue
            for i, line in enumerate(lines):
                if regex.search(line):
                    findings.append(InstrumentationFinding(
                        file_path=path,
                        line_number=i + 1,
                        pattern_name=name,
                        matched_text=line.strip()[:200],
                        category=info["category"],
                        tier=info["tier"],
                        framework=info["framework"],
                    ))
                    break  # one match per pattern per file is enough

    return findings


# =====================================================================
# Phase 6b — boundary detection
# =====================================================================


def _find_boundaries(
    path: str, text: str, language: str
) -> list[BoundaryPoint]:
    boundaries: list[BoundaryPoint] = []
    patterns = P.BOUNDARY_PATTERNS.get(language, {})
    lines = text.split("\n")

    for name, info in patterns.items():
        for regex_str in info["patterns"]:
            try:
                regex = re.compile(regex_str)
            except re.error:
                continue
            for i, line in enumerate(lines):
                if regex.search(line):
                    boundaries.append(BoundaryPoint(
                        file_path=path,
                        line_number=i + 1,
                        boundary_type=info["type"],
                        matched_text=line.strip()[:200],
                        has_instrumentation=False,  # determined later
                    ))

    return boundaries


# =====================================================================
# Phase 6c — anti-pattern detection
# =====================================================================


def _find_anti_patterns(
    path: str, text: str, language: str
) -> list[AntiPatternFinding]:
    findings: list[AntiPatternFinding] = []
    patterns = P.ANTI_PATTERNS.get(language, {})
    lines = text.split("\n")

    for name, info in patterns.items():
        multiline = info.get("multiline", False)
        search_text = text if multiline else None

        for regex_str in info["patterns"]:
            try:
                regex = re.compile(regex_str, re.MULTILINE)
            except re.error:
                continue

            if multiline:
                for m in regex.finditer(search_text):
                    line_no = text[:m.start()].count("\n") + 1
                    findings.append(AntiPatternFinding(
                        file_path=path,
                        line_number=line_no,
                        pattern_name=name,
                        matched_text=m.group().strip()[:200],
                        severity=info["severity"],
                        description=info["description"],
                        recommendation=info["recommendation"],
                    ))
            else:
                for i, line in enumerate(lines):
                    if regex.search(line):
                        findings.append(AntiPatternFinding(
                            file_path=path,
                            line_number=i + 1,
                            pattern_name=name,
                            matched_text=line.strip()[:200],
                            severity=info["severity"],
                            description=info["description"],
                            recommendation=info["recommendation"],
                        ))

    return findings


# =====================================================================
# Phase 7 — sink / destination detection
# =====================================================================


def _find_sinks(path: str, text: str) -> list[SinkFinding]:
    sinks: list[SinkFinding] = []
    lines = text.split("\n")

    for sink_type, regex_list in P.SINK_PATTERNS.items():
        for regex_str in regex_list:
            try:
                regex = re.compile(regex_str, re.IGNORECASE)
            except re.error:
                continue
            for i, line in enumerate(lines):
                if regex.search(line):
                    sinks.append(SinkFinding(
                        sink_type=sink_type,
                        evidence=line.strip()[:200],
                        source_file=path,
                        line_number=i + 1,
                    ))
                    break  # one match per sink type per file

    return sinks


# =====================================================================
# Phase 8 — mark boundaries as instrumented or not
# =====================================================================


def _mark_boundary_instrumentation(result: RepoScanResult):
    """
    A boundary is considered instrumented if the same file contains
    at least one instrumentation finding (logging/tracing/metrics/apm).
    """
    instrumented_files: set[str] = {
        f.file_path for f in result.instrumentation_findings
    }
    for bp in result.boundary_points:
        bp.has_instrumentation = bp.file_path in instrumented_files


# =====================================================================
# Helpers
# =====================================================================


def _lang_for_path(path: str) -> Optional[str]:
    ext = os.path.splitext(path)[1].lower()
    return P.LANGUAGE_EXTENSIONS.get(ext)


def _is_test_file(path: str) -> bool:
    lower = path.lower()
    return any(ind in lower for ind in P.TEST_PATH_INDICATORS)
