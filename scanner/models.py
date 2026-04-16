"""Data models for scan results."""

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class InstrumentationTier(Enum):
    TIER_0 = 0   # Debug/print only (anti-pattern)
    TIER_1 = 1   # Basic logging framework
    TIER_2 = 2   # Structured logging with context
    TIER_3 = 3   # Distributed tracing (OTel / APM)
    TIER_4 = 4   # Full observability (traces + metrics + structured logs + health)

    @property
    def label(self) -> str:
        labels = {
            0: "Debug/Print Only",
            1: "Basic Logging",
            2: "Structured Logging",
            3: "Distributed Tracing",
            4: "Full Observability",
        }
        return labels.get(self.value, "Unknown")


class Severity(Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class FindingCategory(Enum):
    LOGGING = "logging"
    TRACING = "tracing"
    METRICS = "metrics"
    HEALTH_CHECK = "health_check"
    APM = "apm"
    ERROR_HANDLING = "error_handling"


# ── File-level findings ──────────────────────────────────────


@dataclass
class InstrumentationFinding:
    file_path: str
    line_number: int
    pattern_name: str
    matched_text: str
    category: str        # logging | tracing | metrics | apm | health_check
    tier: int
    framework: str       # e.g. "opentelemetry", "winston", "serilog"


@dataclass
class AntiPatternFinding:
    file_path: str
    line_number: int
    pattern_name: str
    matched_text: str
    severity: str        # low | medium | high | critical
    description: str
    recommendation: str


@dataclass
class BoundaryPoint:
    file_path: str
    line_number: int
    boundary_type: str   # http_handler | db_access | http_client | message_queue | cache
    matched_text: str
    has_instrumentation: bool


# ── Dependency-level findings ────────────────────────────────


@dataclass
class ObservabilityDependency:
    package_name: str
    category: str          # logging | tracing | metrics | apm
    framework: str         # e.g. "opentelemetry", "datadog"
    tier: int
    source_file: str       # which manifest file declared it


# ── Sink / destination findings ──────────────────────────────


@dataclass
class SinkFinding:
    sink_type: str         # splunk | dynatrace | elk | cloudwatch | otlp | appinsights | datadog
    evidence: str          # the text that matched
    source_file: str
    line_number: int


# ── Repo-level results ───────────────────────────────────────


@dataclass
class ConfidenceScore:
    stack_detection: float    # 0-1  how confident we are about the stack
    file_coverage: float      # 0-1  what fraction of source files we analyzed
    pattern_precision: float  # 0-1  quality of pattern matches
    config_evidence: float    # 0-1  did we find concrete config
    overall: float = 0.0     # 0-100

    def compute(self):
        weights = {
            "stack_detection": 0.25,
            "file_coverage": 0.20,
            "pattern_precision": 0.30,
            "config_evidence": 0.25,
        }
        raw = (
            self.stack_detection * weights["stack_detection"]
            + self.file_coverage * weights["file_coverage"]
            + self.pattern_precision * weights["pattern_precision"]
            + self.config_evidence * weights["config_evidence"]
        )
        self.overall = round(raw * 100, 1)
        return self.overall


@dataclass
class RepoScanResult:
    repo_name: str
    provider: str                    # azuredevops | github
    project_name: str = ""           # ADO project
    repo_url: str = ""

    # Detected tech
    languages: list = field(default_factory=list)
    frameworks: list = field(default_factory=list)

    # Files scanned
    total_files: int = 0
    files_analyzed: int = 0

    # Findings
    instrumentation_findings: list = field(default_factory=list)
    anti_patterns: list = field(default_factory=list)
    boundary_points: list = field(default_factory=list)
    observability_deps: list = field(default_factory=list)
    sinks: list = field(default_factory=list)

    # Computed scores
    instrumentation_tier: int = 0
    health_score: float = 0.0
    confidence: ConfidenceScore = field(default_factory=lambda: ConfidenceScore(0, 0, 0, 0))

    # Gaps
    gap_summary: str = ""
    uninstrumented_boundaries: int = 0
    total_boundaries: int = 0

    # Error info
    scan_error: Optional[str] = None

    def compute_scores(self):
        """Compute tier, health score, and confidence after analysis."""
        # ── Instrumentation tier ──
        cats = {f.category for f in self.instrumentation_findings}
        dep_cats = {d.category for d in self.observability_deps}
        all_cats = cats | dep_cats

        has_logging = "logging" in all_cats
        has_tracing = "tracing" in all_cats
        has_metrics = "metrics" in all_cats
        has_health = "health_check" in all_cats
        has_apm = "apm" in all_cats

        tier_vals = {f.tier for f in self.instrumentation_findings}
        dep_tiers = {d.tier for d in self.observability_deps}
        all_tiers = tier_vals | dep_tiers

        if has_tracing and has_metrics and has_logging and (has_health or has_apm):
            self.instrumentation_tier = 4
        elif has_tracing or has_apm or 3 in all_tiers:
            self.instrumentation_tier = 3
        elif 2 in all_tiers:
            self.instrumentation_tier = 2
        elif has_logging or 1 in all_tiers:
            self.instrumentation_tier = 1
        else:
            self.instrumentation_tier = 0 if not self.instrumentation_findings else 0

        # ── Boundary gap analysis ──
        self.total_boundaries = len(self.boundary_points)
        self.uninstrumented_boundaries = sum(
            1 for b in self.boundary_points if not b.has_instrumentation
        )
        if self.total_boundaries > 0:
            ratio = self.uninstrumented_boundaries / self.total_boundaries
            self.gap_summary = (
                f"{self.uninstrumented_boundaries}/{self.total_boundaries} "
                f"boundaries lack instrumentation ({ratio:.0%})"
            )
        else:
            self.gap_summary = "No boundary points detected"

        # ── Health score (0-100) ──
        tier_base = {0: 10, 1: 30, 2: 50, 3: 70, 4: 90}
        score = tier_base.get(self.instrumentation_tier, 0)

        # Anti-pattern penalty
        severity_weight = {"critical": 8, "high": 5, "medium": 3, "low": 1}
        ap_penalty = sum(
            severity_weight.get(a.severity, 1) for a in self.anti_patterns
        )
        score -= min(ap_penalty, 35)

        # Gap penalty
        if self.total_boundaries > 0:
            gap_ratio = self.uninstrumented_boundaries / self.total_boundaries
            score -= gap_ratio * 25

        # Bonus for concrete sinks configured
        if self.sinks:
            score += 5

        self.health_score = round(max(0, min(100, score)), 1)

        # ── Confidence ──
        self.confidence.stack_detection = 0.9 if self.languages else 0.2

        if self.total_files > 0:
            self.confidence.file_coverage = min(
                self.files_analyzed / self.total_files, 1.0
            )
        else:
            self.confidence.file_coverage = 0.1

        high_tier_matches = sum(
            1 for f in self.instrumentation_findings if f.tier >= 2
        )
        total_matches = len(self.instrumentation_findings)
        if total_matches > 0:
            self.confidence.pattern_precision = min(
                high_tier_matches / total_matches + 0.3, 1.0
            )
        else:
            self.confidence.pattern_precision = 0.3

        self.confidence.config_evidence = (
            min(0.3 + len(self.sinks) * 0.15, 1.0) if self.sinks else 0.1
        )
        self.confidence.compute()
