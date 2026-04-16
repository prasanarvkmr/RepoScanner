"""Generate a self-contained HTML dashboard report."""

import html
import logging
import re
from datetime import datetime
from typing import Sequence

from ..models import RepoScanResult

log = logging.getLogger(__name__)

_TIER_LABELS = {
    0: "Tier 0 – Debug/Print",
    1: "Tier 1 – Basic Logging",
    2: "Tier 2 – Structured Logging",
    3: "Tier 3 – Distributed Tracing",
    4: "Tier 4 – Full Observability",
}


def _esc(val) -> str:
    return html.escape(str(val))


def _health_class(score: float) -> str:
    if score >= 70:
        return "health-good"
    if score >= 50:
        return "health-ok"
    if score >= 30:
        return "health-warn"
    return "health-bad"


def _sev_class(sev: str) -> str:
    return f"sev-{sev}"


def generate_html(results: Sequence[RepoScanResult], output_path: str):
    total = len(results)
    errors = sum(1 for r in results if r.scan_error)
    avg_health = sum(r.health_score for r in results) / total if total else 0
    avg_confidence = sum(r.confidence.overall for r in results) / total if total else 0
    total_anti = sum(len(r.anti_patterns) for r in results)
    total_gaps = sum(r.uninstrumented_boundaries for r in results)

    # tier distribution
    tier_counts = {}
    for r in results:
        t = r.instrumentation_tier
        tier_counts[t] = tier_counts.get(t, 0) + 1

    # health distribution buckets
    h_buckets = {"0-29": 0, "30-49": 0, "50-69": 0, "70-100": 0}
    for r in results:
        s = r.health_score
        if s >= 70:
            h_buckets["70-100"] += 1
        elif s >= 50:
            h_buckets["50-69"] += 1
        elif s >= 30:
            h_buckets["30-49"] += 1
        else:
            h_buckets["0-29"] += 1

    all_sinks = sorted({s.sink_type for r in results for s in r.sinks})

    # ── build HTML ───────────────────────────────────────────
    repo_rows = []
    detail_sections = []
    for r in sorted(results, key=lambda x: x.health_score):
        hcls = _health_class(r.health_score)
        sinks_str = ", ".join(sorted({s.sink_type for s in r.sinks})) or "None detected"
        # Sanitise repo name for use as HTML id (alphanum + hyphen only)
        safe_id = re.sub(r'[^a-zA-Z0-9_-]', '_', r.repo_name)
        repo_rows.append(f"""<tr class="repo-row" data-repo="{_esc(r.repo_name)}" data-safe-id="{safe_id}">
  <td>{_esc(r.repo_name)}</td>
  <td>{_esc(r.provider)}</td>
  <td>{_esc(r.project_name)}</td>
  <td>{_esc(', '.join(r.languages))}</td>
  <td>{_esc(', '.join(r.frameworks))}</td>
  <td>{_esc(_TIER_LABELS.get(r.instrumentation_tier, ''))}</td>
  <td class="{hcls}">{r.health_score}</td>
  <td>{r.confidence.overall}%</td>
  <td>{len(r.anti_patterns)}</td>
  <td>{r.uninstrumented_boundaries}/{r.total_boundaries}</td>
  <td>{_esc(sinks_str)}</td>
  <td>{_esc(r.scan_error or '✓')}</td>
</tr>""")

        # Detail section
        instr_rows = "".join(
            f"<tr><td>{_esc(f.file_path)}</td><td>{f.line_number}</td>"
            f"<td>{_esc(f.category)}</td><td>{f.tier}</td>"
            f"<td>{_esc(f.framework)}</td><td>{_esc(f.matched_text)}</td></tr>"
            for f in r.instrumentation_findings[:50]
        )
        ap_rows = "".join(
            f'<tr><td>{_esc(a.file_path)}</td><td>{a.line_number}</td>'
            f'<td class="{_sev_class(a.severity)}">{_esc(a.severity)}</td>'
            f'<td>{_esc(a.description)}</td><td>{_esc(a.recommendation)}</td></tr>'
            for a in r.anti_patterns[:50]
        )
        gap_rows = "".join(
            f"<tr><td>{_esc(b.file_path)}</td><td>{b.line_number}</td>"
            f"<td>{_esc(b.boundary_type)}</td><td>{_esc(b.matched_text)}</td></tr>"
            for b in r.boundary_points if not b.has_instrumentation
        )
        detail_sections.append(f"""
<div class="detail-panel" id="detail-{safe_id}">
  <h3>{_esc(r.repo_name)} <span class="{hcls}">Health: {r.health_score} | Confidence: {r.confidence.overall}%</span></h3>
  <p>Stack: {_esc(', '.join(r.languages))} | Frameworks: {_esc(', '.join(r.frameworks))} | Files: {r.files_analyzed}/{r.total_files}</p>
  <details><summary>Instrumentation Findings ({len(r.instrumentation_findings)})</summary>
    <table class="sub-table"><tr><th>File</th><th>Line</th><th>Category</th><th>Tier</th><th>Framework</th><th>Match</th></tr>{instr_rows}</table>
  </details>
  <details><summary>Anti-Patterns ({len(r.anti_patterns)})</summary>
    <table class="sub-table"><tr><th>File</th><th>Line</th><th>Severity</th><th>Description</th><th>Recommendation</th></tr>{ap_rows}</table>
  </details>
  <details><summary>Uninstrumented Boundaries ({r.uninstrumented_boundaries})</summary>
    <table class="sub-table"><tr><th>File</th><th>Line</th><th>Boundary Type</th><th>Code</th></tr>{gap_rows}</table>
  </details>
</div>""")

    tier_bars = ""
    max_tc = max(tier_counts.values()) if tier_counts else 1
    for t in range(5):
        cnt = tier_counts.get(t, 0)
        pct = (cnt / max_tc * 100) if max_tc else 0
        tier_bars += f'<div class="bar-row"><span class="bar-label">{_esc(_TIER_LABELS[t])}</span><div class="bar" style="width:{pct}%">{cnt}</div></div>'

    health_bars = ""
    max_hb = max(h_buckets.values()) if h_buckets else 1
    colors = {"0-29": "#e74c3c", "30-49": "#e67e22", "50-69": "#f1c40f", "70-100": "#2ecc71"}
    for bucket, cnt in h_buckets.items():
        pct = (cnt / max_hb * 100) if max_hb else 0
        health_bars += f'<div class="bar-row"><span class="bar-label">{bucket}</span><div class="bar" style="width:{pct}%;background:{colors[bucket]}">{cnt}</div></div>'

    page = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Instrumentation Assessment Report</title>
<style>
*{{box-sizing:border-box;margin:0;padding:0}}
body{{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;background:#f0f2f5;color:#1a1a2e;line-height:1.5;padding:20px}}
header{{background:linear-gradient(135deg,#1a1a2e,#16213e);color:#fff;padding:28px 32px;border-radius:12px;margin-bottom:24px}}
header h1{{font-size:1.8rem;margin-bottom:4px}}
header p{{opacity:.8;font-size:.9rem}}
.cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:16px;margin-bottom:24px}}
.card{{background:#fff;border-radius:10px;padding:20px;box-shadow:0 2px 8px rgba(0,0,0,.08)}}
.card .val{{font-size:1.8rem;font-weight:700;margin:4px 0}}
.card .lbl{{font-size:.82rem;color:#666}}
.chart-section{{display:grid;grid-template-columns:1fr 1fr;gap:20px;margin-bottom:24px}}
.chart-box{{background:#fff;border-radius:10px;padding:20px;box-shadow:0 2px 8px rgba(0,0,0,.08)}}
.chart-box h2{{font-size:1rem;margin-bottom:12px;color:#333}}
.bar-row{{display:flex;align-items:center;margin-bottom:6px}}
.bar-label{{width:200px;font-size:.82rem;color:#555}}
.bar{{background:#4472C4;color:#fff;font-size:.78rem;padding:3px 8px;border-radius:4px;min-width:28px;text-align:center}}
.filter-bar{{margin-bottom:16px;display:flex;gap:12px;align-items:center}}
.filter-bar input,.filter-bar select{{padding:8px 12px;border:1px solid #ccc;border-radius:6px;font-size:.9rem}}
table.main{{width:100%;border-collapse:collapse;background:#fff;border-radius:10px;overflow:hidden;box-shadow:0 2px 8px rgba(0,0,0,.08);margin-bottom:24px}}
table.main th{{background:#4472C4;color:#fff;padding:10px 12px;text-align:left;font-size:.82rem;cursor:pointer;white-space:nowrap;user-select:none}}
table.main th:hover{{background:#3a62ad}}
table.main td{{padding:8px 12px;border-bottom:1px solid #eee;font-size:.84rem}}
table.main tr:hover{{background:#f5f8ff}}
.repo-row{{cursor:pointer}}
.sub-table{{width:100%;border-collapse:collapse;margin-top:8px;font-size:.8rem}}
.sub-table th{{background:#e8eef7;padding:6px 8px;text-align:left}}
.sub-table td{{padding:4px 8px;border-bottom:1px solid #f0f0f0}}
.detail-panel{{background:#fff;border-radius:10px;padding:20px;margin-bottom:12px;box-shadow:0 1px 4px rgba(0,0,0,.06);display:none}}
.detail-panel.active{{display:block}}
.detail-panel h3{{margin-bottom:8px;font-size:1rem}}
.detail-panel p{{font-size:.84rem;color:#666;margin-bottom:12px}}
details{{margin-bottom:10px}}
summary{{cursor:pointer;font-weight:600;padding:6px 0;font-size:.9rem;color:#4472C4}}
.health-good{{background:#c6efce;color:#006100;font-weight:700;padding:3px 8px;border-radius:4px}}
.health-ok{{background:#ffeb9c;color:#9c5700;font-weight:700;padding:3px 8px;border-radius:4px}}
.health-warn{{background:#fcd5b4;color:#974700;font-weight:700;padding:3px 8px;border-radius:4px}}
.health-bad{{background:#ffc7ce;color:#9c0006;font-weight:700;padding:3px 8px;border-radius:4px}}
.sev-critical{{background:#9c0006;color:#fff;padding:2px 6px;border-radius:3px}}
.sev-high{{background:#e74c3c;color:#fff;padding:2px 6px;border-radius:3px}}
.sev-medium{{background:#e67e22;color:#fff;padding:2px 6px;border-radius:3px}}
.sev-low{{background:#f1c40f;color:#333;padding:2px 6px;border-radius:3px}}
.sink-list{{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px}}
.sink-tag{{background:#e8eef7;padding:4px 10px;border-radius:12px;font-size:.8rem}}
@media(max-width:900px){{.chart-section{{grid-template-columns:1fr}}.cards{{grid-template-columns:repeat(2,1fr)}}}}
</style>
</head>
<body>
<header>
  <h1>Enterprise Instrumentation Assessment</h1>
  <p>Generated {datetime.now():%Y-%m-%d %H:%M} &middot; {total} repositories scanned</p>
</header>

<section class="cards">
  <div class="card"><div class="lbl">Total Repos</div><div class="val">{total}</div></div>
  <div class="card"><div class="lbl">Avg Health Score</div><div class="val">{avg_health:.1f}</div></div>
  <div class="card"><div class="lbl">Avg Confidence</div><div class="val">{avg_confidence:.1f}%</div></div>
  <div class="card"><div class="lbl">Anti-Patterns Found</div><div class="val">{total_anti}</div></div>
  <div class="card"><div class="lbl">Uninstrumented Boundaries</div><div class="val">{total_gaps}</div></div>
  <div class="card"><div class="lbl">Scan Errors</div><div class="val">{errors}</div></div>
</section>

<section class="chart-section">
  <div class="chart-box">
    <h2>Instrumentation Tier Distribution</h2>
    {tier_bars}
  </div>
  <div class="chart-box">
    <h2>Health Score Distribution</h2>
    {health_bars}
  </div>
</section>

<section>
  <h2 style="margin-bottom:8px;">Telemetry Destinations Detected</h2>
  <div class="sink-list" style="margin-bottom:20px;">
    {''.join(f'<span class="sink-tag">{_esc(s)}</span>' for s in all_sinks) or '<span class="sink-tag">None</span>'}
  </div>
</section>

<section>
  <h2 style="margin-bottom:12px;">Repository Assessment</h2>
  <div class="filter-bar">
    <input type="text" id="search" placeholder="Search repos…" oninput="filterTable()">
    <select id="tierFilter" onchange="filterTable()">
      <option value="">All Tiers</option>
      <option value="Tier 0">Tier 0</option>
      <option value="Tier 1">Tier 1</option>
      <option value="Tier 2">Tier 2</option>
      <option value="Tier 3">Tier 3</option>
      <option value="Tier 4">Tier 4</option>
    </select>
    <select id="healthFilter" onchange="filterTable()">
      <option value="">All Health</option>
      <option value="good">Good (70+)</option>
      <option value="ok">OK (50-69)</option>
      <option value="warn">Warn (30-49)</option>
      <option value="bad">Bad (&lt;30)</option>
    </select>
  </div>
  <table class="main" id="repoTable">
    <thead>
      <tr>
        <th onclick="sortTable(0)">Repository ⇕</th>
        <th onclick="sortTable(1)">Provider ⇕</th>
        <th onclick="sortTable(2)">Project ⇕</th>
        <th onclick="sortTable(3)">Languages</th>
        <th onclick="sortTable(4)">Frameworks</th>
        <th onclick="sortTable(5)">Tier ⇕</th>
        <th onclick="sortTable(6)">Health ⇕</th>
        <th onclick="sortTable(7)">Confidence ⇕</th>
        <th onclick="sortTable(8)">Anti-Patterns ⇕</th>
        <th onclick="sortTable(9)">Gaps</th>
        <th>Sinks</th>
        <th>Status</th>
      </tr>
    </thead>
    <tbody>
      {''.join(repo_rows)}
    </tbody>
  </table>
</section>

<section id="detailsSection">
  <h2 style="margin-bottom:12px;">Repository Details</h2>
  <p style="color:#666;font-size:.85rem;margin-bottom:16px;">Click a row above to view detailed findings.</p>
  {''.join(detail_sections)}
</section>

<script>
function filterTable(){{
  const q=document.getElementById('search').value.toLowerCase();
  const t=document.getElementById('tierFilter').value;
  const h=document.getElementById('healthFilter').value;
  document.querySelectorAll('#repoTable tbody tr').forEach(r=>{{
    const txt=r.textContent.toLowerCase();
    const tier=r.children[5].textContent;
    const score=parseFloat(r.children[6].textContent);
    let show=txt.includes(q);
    if(t&&!tier.includes(t))show=false;
    if(h==='good'&&score<70)show=false;
    if(h==='ok'&&(score<50||score>=70))show=false;
    if(h==='warn'&&(score<30||score>=50))show=false;
    if(h==='bad'&&score>=30)show=false;
    r.style.display=show?'':'none';
  }});
}}
let sortDir={{}};
function sortTable(col){{
  const tb=document.querySelector('#repoTable tbody');
  const rows=Array.from(tb.rows);
  sortDir[col]=!sortDir[col];
  rows.sort((a,b)=>{{
    let av=a.cells[col].textContent.trim();
    let bv=b.cells[col].textContent.trim();
    const an=parseFloat(av),bn=parseFloat(bv);
    if(!isNaN(an)&&!isNaN(bn))return sortDir[col]?an-bn:bn-an;
    return sortDir[col]?av.localeCompare(bv):bv.localeCompare(av);
  }});
  rows.forEach(r=>tb.appendChild(r));
}}
document.querySelectorAll('.repo-row').forEach(r=>{{
  r.addEventListener('click',()=>{{
    document.querySelectorAll('.detail-panel').forEach(d=>d.classList.remove('active'));
    const safeid=r.dataset.safeId;
    const el=document.getElementById('detail-'+safeid);
    if(el){{el.classList.add('active');el.scrollIntoView({{behavior:'smooth',block:'start'}})}}
  }});
}});
</script>
</body>
</html>"""

    with open(output_path, "w", encoding="utf-8") as fh:
        fh.write(page)
    log.info("HTML report written to %s", output_path)
