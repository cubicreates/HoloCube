"""Holocube M12 Zero-Dependency Local CEO & QA Dashboard.

Generates an offline, XSS-safe, single-file HTML cockpit for inspecting project state,
active workflows, ready/claimed backlog tasks, OpenSpec changes, durable memories,
outbound External Mega Prompts (with 1-click Copy), and QA/SecOps posture.
Live serving is strictly restricted to loopback (`127.0.0.1` / `localhost`).
"""

from __future__ import annotations

import html
import http.server
import socketserver
from pathlib import Path
from typing import Any

from .errors import CeoBrief, EXIT_SANDBOX_OR_PERMISSION_BLOCKED, HolocubeError
from .output import utc_now_iso
from .paths import safe_write_bytes
from .storage import load_project_identity
from .strict_json import load_file_strict
from .task_memory import project_prime


def _collect_dashboard_data(project_dir: str | Path) -> dict[str, Any]:
    pdir, meta = load_project_identity(project_dir)
    prime = project_prime(project_dir=pdir)

    mega_prompts: list[dict[str, Any]] = []
    out_dir = pdir / ".holocube" / "handovers" / "outbound"
    if out_dir.is_dir():
        for fp in sorted(out_dir.glob("*.mega-prompt.md")):
            mega_prompts.append(
                {
                    "filename": fp.name,
                    "path": str(fp),
                    "content": fp.read_text(encoding="utf-8", errors="replace"),
                }
            )

    secops_incidents: list[dict[str, Any]] = []
    sec_dir = pdir / ".holocube" / "security" / "incidents"
    if sec_dir.is_dir():
        for fp in sorted(sec_dir.glob("*.json")):
            try:
                inc = load_file_strict(fp)
                secops_incidents.append(
                    {
                        "incident_id": inc.get("incident_id", fp.stem),
                        "severity": inc.get("severity", "UNKNOWN"),
                        "state": inc.get("state", "UNKNOWN"),
                        "summary": inc.get("summary", ""),
                    }
                )
            except Exception:
                continue

    qa_reports: list[str] = []
    qa_dir = pdir / ".holocube" / "qa"
    if qa_dir.is_dir():
        qa_reports = sorted(p.name for p in qa_dir.iterdir() if p.is_file())

    active_hives: list[dict[str, Any]] = []
    hive_dir = pdir / ".holocube" / "hive"
    if hive_dir.is_dir():
        for fp in sorted(hive_dir.glob("*.json")):
            try:
                hv = load_file_strict(fp)
                done_cnt = sum(1 for s in hv.get("slices", []) if s.get("status") == "COMPLETED")
                active_hives.append(
                    {
                        "hive_id": hv.get("hive_id", fp.stem),
                        "queen": hv.get("queen_department", "Development"),
                        "mode": hv.get("execution_mode", "HIVE_PARALLEL"),
                        "status": hv.get("status", "ACTIVE"),
                        "progress": f"{done_cnt}/{len(hv.get('slices', []))}",
                        "goal": hv.get("goal", ""),
                    }
                )
            except Exception:
                continue

    guard_mode = "Standard"
    guard_file = pdir / ".holocube" / "guard" / "state.json"
    if guard_file.is_file():
        try:
            guard_mode = str(load_file_strict(guard_file).get("approval_mode", "Standard"))
        except Exception:
            pass

    return {
        "generated_utc": utc_now_iso(),
        "project_dir": str(pdir),
        "meta": meta,
        "prime": prime,
        "mega_prompts": mega_prompts,
        "secops_incidents": secops_incidents,
        "qa_reports": qa_reports,
        "active_hives": active_hives,
        "guard_mode": guard_mode,
    }


def render_dashboard_html(*, project_dir: str | Path) -> str:
    data = _collect_dashboard_data(project_dir)
    meta = data["meta"]
    prime = data["prime"]
    esc = html.escape

    def _li(items: list[str], empty_msg: str) -> str:
        if not items:
            return f'<li class="muted">{esc(empty_msg)}</li>'
        return "\n".join(items)

    ready_html = _li(
        [f'<li><span class="badge">P{t["priority"]}</span> <code>{esc(t["task_id"])}</code> — {esc(t["title"])}</li>' for t in prime["ready_tasks"]],
        "No unblocked open tasks.",
    )
    inprog_html = _li(
        [f'<li><span class="badge warn">{esc(str(t.get("owner") or "Dev"))}</span> <code>{esc(t["task_id"])}</code> — {esc(t["title"])}</li>' for t in prime["in_progress_tasks"]],
        "No tasks currently claimed.",
    )
    wf_html = _li(
        [f'<li><code>{esc(str(w["workflow_id"]))}</code> — <strong>{esc(str(w["state"]))}</strong> (stage: {esc(str(w["current_stage"]))})</li>' for w in prime["active_workflows"]],
        "No active SDLC workflows.",
    )
    changes_html = _li(
        [f'<li><code>.holocube/changes/{esc(c)}/</code></li>' for c in prime["active_openspec_changes"]],
        "No active OpenSpec change bundles.",
    )
    mem_html = _li(
        [f'<li><code>{esc(m["key"])}</code> <span class="muted">[{esc(m["category"])}]</span> — {esc(m["note"])}</li>' for m in prime["durable_memories"]],
        "No durable memories recorded yet.",
    )
    sec_html = _li(
        [f'<li><span class="badge danger">{esc(str(i["severity"]))}</span> <code>{esc(str(i["incident_id"]))}</code> ({esc(str(i["state"]))}) — {esc(str(i["summary"]))}</li>' for i in data["secops_incidents"]],
        "No open SecOps incidents.",
    )
    qa_html = _li(
        [f'<li><code>.holocube/qa/{esc(r)}</code></li>' for r in data["qa_reports"]],
        "No QA reports generated yet.",
    )
    hives_html = _li(
        [
            f'<li><span class="badge">{esc(str(h["queen"]))}</span> <code>{esc(str(h["hive_id"]))}</code> ({esc(str(h["mode"]))} · {esc(str(h["progress"]))}) — {esc(str(h["goal"]))}</li>'
            for h in data["active_hives"]
        ],
        "No active Queen-Bee Hives.",
    )

    mp_cards = []
    for idx, mp in enumerate(data["mega_prompts"]):
        mp_cards.append(
            f"""<div class="mp-box">
  <div class="mp-head">
    <strong>{esc(mp['filename'])}</strong>
    <button onclick="copyMp('mp-{idx}')">Copy Mega Prompt</button>
  </div>
  <textarea id="mp-{idx}" readonly rows="8">{esc(mp['content'])}</textarea>
</div>"""
        )
    mp_section = "\n".join(mp_cards) if mp_cards else '<p class="muted">No outbound External Mega Prompts yet. Run <code>holocube handover mega-prompt</code>.</p>'

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Holocube CEO Cockpit — {esc(meta['project_slug'])}</title>
<style>
  :root {{ --bg:#0f172a; --card:#1e293b; --fg:#f8fafc; --muted:#94a3b8; --accent:#38bdf8; --warn:#f59e0b; --danger:#ef4444; --border:#334155; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif; background:var(--bg); color:var(--fg); padding:24px; line-height:1.5; }}
  header {{ display:flex; flex-wrap:wrap; justify-content:space-between; align-items:center; border-bottom:1px solid var(--border); padding-bottom:16px; margin-bottom:20px; }}
  h1 {{ margin:0; font-size:1.4rem; }}
  .pill {{ display:inline-block; background:#1d4ed8; color:#fff; padding:3px 10px; border-radius:999px; font-size:0.8rem; margin-left:8px; }}
  .grid {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(320px,1fr)); gap:16px; }}
  .card {{ background:var(--card); border:1px solid var(--border); border-radius:10px; padding:16px; }}
  .card h2 {{ margin:0 0 10px; font-size:1rem; color:var(--accent); }}
  ul {{ margin:0; padding-left:18px; }}
  li {{ margin:6px 0; }}
  code {{ background:#0b1220; padding:2px 6px; border-radius:4px; font-size:0.85em; }}
  .muted {{ color:var(--muted); }}
  .badge {{ background:#0284c7; color:#fff; padding:1px 6px; border-radius:4px; font-size:0.75rem; margin-right:4px; }}
  .badge.warn {{ background:var(--warn); color:#111; }}
  .badge.danger {{ background:var(--danger); }}
  .mp-box {{ margin-top:10px; border:1px solid var(--border); border-radius:8px; padding:10px; background:#0b1220; }}
  .mp-head {{ display:flex; justify-content:space-between; align-items:center; margin-bottom:8px; }}
  textarea {{ width:100%; background:#020617; color:#e2e8f0; border:1px solid var(--border); border-radius:6px; padding:8px; font-family:ui-monospace,Consolas,monospace; font-size:0.8rem; }}
  button {{ background:var(--accent); color:#0f172a; border:none; padding:6px 12px; border-radius:6px; font-weight:600; cursor:pointer; }}
  button:hover {{ opacity:0.9; }}
</style>
</head>
<body>
<header>
  <div>
    <h1>Holocube CEO Cockpit — {esc(meta['project_slug'])} <span class="pill">{esc(meta.get('classification', 'TBD'))}</span></h1>
    <div class="muted">Project ID: <code>{esc(meta['project_id'])}</code> · Version: <code>{esc(meta['version_id'])}</code> · Snapshot: {esc(data['generated_utc'])}</div>
  </div>
  <div class="muted">{esc(prime['sidebar_token_rule'])}</div>
</header>
<div class="grid">
  <section class="card"><h2>Ready Backlog Tasks</h2><ul>{ready_html}</ul></section>
  <section class="card"><h2>In-Progress Claimed Tasks</h2><ul>{inprog_html}</ul></section>
  <section class="card"><h2>Active SDLC Workflows</h2><ul>{wf_html}</ul></section>
  <section class="card"><h2>Active OpenSpec Changes</h2><ul>{changes_html}</ul></section>
  <section class="card"><h2>Durable Project Memories</h2><ul>{mem_html}</ul></section>
  <section class="card"><h2>QA Reports &amp; SecOps Posture</h2><ul>{qa_html}</ul><hr style="border-color:var(--border);margin:10px 0;"><ul>{sec_html}</ul></section>
  <section class="card"><h2>Queen-Bee Hives &amp; Mission Control</h2><div style="margin-bottom:8px;">Autonomy Mode: <span class="badge warn">{esc(str(data["guard_mode"]))}</span> <button style="margin-left:8px;padding:3px 8px;font-size:0.75rem;" onclick="copyText('Pause all active workflows and set Holocube guard mode back to Standard (Take Back Control).')">Copy Take Back Control</button></div><ul>{hives_html}</ul></section>
</div>
<section class="card" style="margin-top:16px;">
  <h2>Quick Prompts for Beginners (1-Click Copy &amp; Paste Into Your AI Sidebar)</h2>
  <div class="grid" style="margin-top:8px;">
    <div class="mp-box"><div class="mp-head"><strong>1. Start a New Idea</strong><button onclick="copyText('Set up Holocube in this folder and give me a Planning Mega Prompt for my idea: ')">Copy</button></div><div class="muted">Starts Planning in an external chatbot (0 coding tokens).</div></div>
    <div class="mp-box"><div class="mp-head"><strong>2. Design + Anti-Slop UI</strong><button onclick="copyText('Here is the plan from my external chat. Import it, generate a custom anti-slop UI design system, and review the design with fresh Goldfish eyes.')">Copy</button></div><div class="muted">Locks UI palette/fonts &amp; runs 5-stage fresh-eye review.</div></div>
    <div class="mp-box"><div class="mp-head"><strong>3. Build Like a Senior Eng</strong><button onclick="copyText('Start building the next ready task using TDD, then review your own code with a fresh Code Goldfish.')">Copy</button></div><div class="muted">Red/Green TDD + fresh Code Goldfish diff audit.</div></div>
    <div class="mp-box"><div class="mp-head"><strong>4. QA &amp; Hack Before Launch</strong><button onclick="copyText('Run independent QA and Sidebar-Powered Strix security testing on my local app.')">Copy</button></div><div class="muted">Live browser QA + PoC-verified security red-team.</div></div>
  </div>
</section>
<section class="card" style="margin-top:16px;">
  <h2>External Chatbot Mega Prompts (1-Click Courier)</h2>
  {mp_section}
</section>
<script>
function copyMp(id) {{
  const el = document.getElementById(id);
  el.select();
  navigator.clipboard ? navigator.clipboard.writeText(el.value) : document.execCommand('copy');
}}
function copyText(txt) {{
  if (navigator.clipboard) {{ navigator.clipboard.writeText(txt); return; }}
  const ta = document.createElement('textarea');
  ta.value = txt; document.body.appendChild(ta); ta.select();
  document.execCommand('copy'); document.body.removeChild(ta);
}}
</script>
</body>
</html>
"""


def dashboard_export(*, project_dir: str | Path, output_path: str | Path) -> dict[str, Any]:
    html_str = render_dashboard_html(project_dir=project_dir)
    out = Path(output_path).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    safe_write_bytes(out, html_str.encode("utf-8"), [out.parent])
    return {"exported": True, "output_path": str(out), "bytes": len(html_str.encode("utf-8"))}


def dashboard_serve(*, project_dir: str | Path, host: str = "127.0.0.1", port: int = 8765) -> dict[str, Any]:
    if host not in ("127.0.0.1", "localhost", "::1"):
        raise HolocubeError(
            error_code="DASHBOARD_NON_LOOPBACK_DENIED",
            message=f"Refusing to bind Holocube dashboard to non-loopback address '{host}'.",
            exit_code=EXIT_SANDBOX_OR_PERMISSION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened=f"Attempted to expose the local CEO dashboard on '{host}'.",
                why_holocube_stopped="Holocube's local dashboard is strictly loopback-only to prevent network exposure.",
                risk_if_ignored="Local project metadata exposed on LAN/public network.",
                action_required="Use --host 127.0.0.1 (default).",
            ),
        )
    pdir, _ = load_project_identity(project_dir)

    class _Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            body = render_dashboard_html(project_dir=pdir).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

    with socketserver.TCPServer((host, port), _Handler) as httpd:
        print(f"Holocube CEO Cockpit running at http://{host}:{port}/ (Ctrl+C to stop)")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass
    return {"served": True, "url": f"http://{host}:{port}/"}
