"""Generate an Excel workbook with multi-sheet instrumentation report."""

import logging
from datetime import datetime
from typing import Sequence

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from ..models import RepoScanResult

log = logging.getLogger(__name__)

# ── colour palette ───────────────────────────────────────────
_GREEN  = PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid")
_YELLOW = PatternFill(start_color="FFEB9C", end_color="FFEB9C", fill_type="solid")
_ORANGE = PatternFill(start_color="FCD5B4", end_color="FCD5B4", fill_type="solid")
_RED    = PatternFill(start_color="FFC7CE", end_color="FFC7CE", fill_type="solid")
_HEADER = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
_HDR_FONT = Font(color="FFFFFF", bold=True, size=11)
_BOLD = Font(bold=True)
_THIN_BORDER = Border(
    left=Side(style="thin"), right=Side(style="thin"),
    top=Side(style="thin"), bottom=Side(style="thin"),
)
_TIER_LABELS = {0: "Tier 0 – Debug/Print", 1: "Tier 1 – Basic Logging",
                2: "Tier 2 – Structured Logging", 3: "Tier 3 – Distributed Tracing",
                4: "Tier 4 – Full Observability"}


def _health_fill(score: float) -> PatternFill:
    if score >= 70:
        return _GREEN
    if score >= 50:
        return _YELLOW
    if score >= 30:
        return _ORANGE
    return _RED


def _auto_width(ws):
    for col in ws.columns:
        max_len = 0
        col_letter = get_column_letter(col[0].column)
        for cell in col:
            try:
                if cell.value:
                    max_len = max(max_len, len(str(cell.value)))
            except Exception:
                pass
        ws.column_dimensions[col_letter].width = min(max_len + 3, 60)


def _write_header(ws, headers: list[str], row: int = 1):
    for c, h in enumerate(headers, 1):
        cell = ws.cell(row=row, column=c, value=h)
        cell.font = _HDR_FONT
        cell.fill = _HEADER
        cell.border = _THIN_BORDER
        cell.alignment = Alignment(horizontal="center", wrap_text=True)


def generate_excel(results: Sequence[RepoScanResult], output_path: str):
    wb = Workbook()

    # ── Sheet 1: Summary ─────────────────────────────────────
    ws = wb.active
    ws.title = "Summary"
    _write_summary_sheet(ws, results)

    # ── Sheet 2: Repo Details ────────────────────────────────
    ws2 = wb.create_sheet("Repo Details")
    _write_repo_details(ws2, results)

    # ── Sheet 3: Instrumentation Findings ────────────────────
    ws3 = wb.create_sheet("Instrumentation")
    _write_instrumentation_sheet(ws3, results)

    # ── Sheet 4: Anti-Patterns ───────────────────────────────
    ws4 = wb.create_sheet("Anti-Patterns")
    _write_anti_patterns_sheet(ws4, results)

    # ── Sheet 5: Gaps ────────────────────────────────────────
    ws5 = wb.create_sheet("Gaps")
    _write_gaps_sheet(ws5, results)

    # ── Sheet 6: Sinks ───────────────────────────────────────
    ws6 = wb.create_sheet("Sinks")
    _write_sinks_sheet(ws6, results)

    wb.save(output_path)
    log.info("Excel report written to %s", output_path)


# ── Sheet writers ────────────────────────────────────────────


def _write_summary_sheet(ws, results: Sequence[RepoScanResult]):
    ws.cell(row=1, column=1, value="Enterprise Instrumentation Assessment").font = Font(bold=True, size=16)
    ws.cell(row=2, column=1, value=f"Generated: {datetime.now():%Y-%m-%d %H:%M}")
    ws.cell(row=3, column=1, value=f"Repositories scanned: {len(results)}")

    total = len(results)
    errors = sum(1 for r in results if r.scan_error)
    avg_health = sum(r.health_score for r in results) / total if total else 0
    avg_confidence = sum(r.confidence.overall for r in results) / total if total else 0

    tier_dist = {}
    for r in results:
        label = _TIER_LABELS.get(r.instrumentation_tier, f"Tier {r.instrumentation_tier}")
        tier_dist[label] = tier_dist.get(label, 0) + 1

    row = 5
    ws.cell(row=row, column=1, value="Metric").font = _BOLD
    ws.cell(row=row, column=2, value="Value").font = _BOLD
    kv = [
        ("Total Repos", total),
        ("Scan Errors", errors),
        ("Avg Health Score", f"{avg_health:.1f}"),
        ("Avg Confidence", f"{avg_confidence:.1f}%"),
        ("Total Anti-Patterns", sum(len(r.anti_patterns) for r in results)),
        ("Total Uninstrumented Boundaries", sum(r.uninstrumented_boundaries for r in results)),
    ]
    for k, v in kv:
        row += 1
        ws.cell(row=row, column=1, value=k)
        ws.cell(row=row, column=2, value=v)

    row += 2
    ws.cell(row=row, column=1, value="Instrumentation Tier Distribution").font = _BOLD
    for label, count in sorted(tier_dist.items()):
        row += 1
        ws.cell(row=row, column=1, value=label)
        ws.cell(row=row, column=2, value=count)

    # Unique sinks across enterprise
    all_sinks = set()
    for r in results:
        for s in r.sinks:
            all_sinks.add(s.sink_type)
    row += 2
    ws.cell(row=row, column=1, value="Telemetry Destinations Detected").font = _BOLD
    for sink in sorted(all_sinks):
        row += 1
        ws.cell(row=row, column=1, value=sink)

    _auto_width(ws)


def _write_repo_details(ws, results: Sequence[RepoScanResult]):
    headers = [
        "Repository", "Provider", "Project", "Languages", "Frameworks",
        "Tier", "Health Score", "Confidence %",
        "Files Total", "Files Analyzed",
        "Instrumentation Findings", "Anti-Patterns",
        "Boundaries Total", "Uninstrumented Boundaries", "Gap Summary",
        "Sinks", "Scan Error",
    ]
    _write_header(ws, headers)

    for i, r in enumerate(results, 2):
        ws.cell(row=i, column=1, value=r.repo_name)
        ws.cell(row=i, column=2, value=r.provider)
        ws.cell(row=i, column=3, value=r.project_name)
        ws.cell(row=i, column=4, value=", ".join(r.languages))
        ws.cell(row=i, column=5, value=", ".join(r.frameworks))
        ws.cell(row=i, column=6, value=_TIER_LABELS.get(r.instrumentation_tier, ""))
        c = ws.cell(row=i, column=7, value=r.health_score)
        c.fill = _health_fill(r.health_score)
        ws.cell(row=i, column=8, value=r.confidence.overall)
        ws.cell(row=i, column=9, value=r.total_files)
        ws.cell(row=i, column=10, value=r.files_analyzed)
        ws.cell(row=i, column=11, value=len(r.instrumentation_findings))
        ws.cell(row=i, column=12, value=len(r.anti_patterns))
        ws.cell(row=i, column=13, value=r.total_boundaries)
        ws.cell(row=i, column=14, value=r.uninstrumented_boundaries)
        ws.cell(row=i, column=15, value=r.gap_summary)
        ws.cell(row=i, column=16, value=", ".join(sorted({s.sink_type for s in r.sinks})))
        ws.cell(row=i, column=17, value=r.scan_error or "")

    _auto_width(ws)


def _write_instrumentation_sheet(ws, results: Sequence[RepoScanResult]):
    headers = ["Repository", "File", "Line", "Pattern", "Category", "Tier", "Framework", "Match"]
    _write_header(ws, headers)
    row = 2
    for r in results:
        for f in r.instrumentation_findings:
            ws.cell(row=row, column=1, value=r.repo_name)
            ws.cell(row=row, column=2, value=f.file_path)
            ws.cell(row=row, column=3, value=f.line_number)
            ws.cell(row=row, column=4, value=f.pattern_name)
            ws.cell(row=row, column=5, value=f.category)
            ws.cell(row=row, column=6, value=f.tier)
            ws.cell(row=row, column=7, value=f.framework)
            ws.cell(row=row, column=8, value=f.matched_text)
            row += 1
    _auto_width(ws)


def _write_anti_patterns_sheet(ws, results: Sequence[RepoScanResult]):
    headers = ["Repository", "File", "Line", "Pattern", "Severity", "Description", "Recommendation", "Match"]
    _write_header(ws, headers)
    row = 2
    sev_fill = {"critical": _RED, "high": _ORANGE, "medium": _YELLOW, "low": _GREEN}
    for r in results:
        for a in r.anti_patterns:
            ws.cell(row=row, column=1, value=r.repo_name)
            ws.cell(row=row, column=2, value=a.file_path)
            ws.cell(row=row, column=3, value=a.line_number)
            ws.cell(row=row, column=4, value=a.pattern_name)
            c = ws.cell(row=row, column=5, value=a.severity)
            c.fill = sev_fill.get(a.severity, _YELLOW)
            ws.cell(row=row, column=6, value=a.description)
            ws.cell(row=row, column=7, value=a.recommendation)
            ws.cell(row=row, column=8, value=a.matched_text)
            row += 1
    _auto_width(ws)


def _write_gaps_sheet(ws, results: Sequence[RepoScanResult]):
    headers = ["Repository", "File", "Line", "Boundary Type", "Code", "Instrumented?"]
    _write_header(ws, headers)
    row = 2
    for r in results:
        for bp in r.boundary_points:
            if not bp.has_instrumentation:
                ws.cell(row=row, column=1, value=r.repo_name)
                ws.cell(row=row, column=2, value=bp.file_path)
                ws.cell(row=row, column=3, value=bp.line_number)
                ws.cell(row=row, column=4, value=bp.boundary_type)
                ws.cell(row=row, column=5, value=bp.matched_text)
                c = ws.cell(row=row, column=6, value="NO")
                c.fill = _RED
                row += 1
    _auto_width(ws)


def _write_sinks_sheet(ws, results: Sequence[RepoScanResult]):
    headers = ["Repository", "Sink Type", "Evidence", "Source File", "Line"]
    _write_header(ws, headers)
    row = 2
    for r in results:
        for s in r.sinks:
            ws.cell(row=row, column=1, value=r.repo_name)
            ws.cell(row=row, column=2, value=s.sink_type)
            ws.cell(row=row, column=3, value=s.evidence)
            ws.cell(row=row, column=4, value=s.source_file)
            ws.cell(row=row, column=5, value=s.line_number)
            row += 1
    _auto_width(ws)
