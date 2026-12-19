"""'How it works' diagrams of a project (item 78, V2-11): Mermaid text written by the team, drawn in the window.

A diagram is a small Mermaid file in the project (docs/diagrams/<topic>-v<n>.mmd), so it is saved in Git with the code.
The app draws it with its own copy of Mermaid in a sandboxed frame without network. Before a diagram is recorded, the
app draws it once in a hidden browser, so a mistake goes back to the diagrammer and not to the user.
The overall picture uses the topic "architecture"; a new version says which parts it added or lost.
"""
from __future__ import annotations

import html
import json
import re
import secrets
import subprocess
import tempfile
import time
import uuid
from pathlib import Path

from . import iterations, projects, winhelpers

KINDS = {"flowchart": "flow", "graph": "flow", "sequenceDiagram": "sequence", "stateDiagram-v2": "states", "stateDiagram": "states",
         "erDiagram": "data", "classDiagram": "classes", "timeline": "timeline", "mindmap": "mind map"}
MAX_SOURCE = 12_000
FOLDER = Path("docs") / "diagrams"
MERMAID = Path(__file__).parent / "ui" / "vendor" / "mermaid.min.js"


def available() -> bool:
    return MERMAID.is_file()


def _inside(slug: str, rel: str) -> Path:
    folder = projects.project_dir(slug).resolve()
    p = (folder / str(rel or "")).resolve()
    if folder not in p.parents or not p.is_file():
        raise ValueError(f"{rel} is not a file in the project folder.")
    return p


def items(slug: str) -> list[dict]:
    return list((projects.load(slug) or {}).get("diagrams") or [])


def clean(source: str) -> tuple[str, str]:
    """(Mermaid text, its kind); ValueError says what to change."""
    text = str(source or "").replace("\r\n", "\n").strip()
    m = re.fullmatch(r"```(?:mermaid)?\s*\n(.*?)\n?```", text, re.S)
    text = (m.group(1) if m else text).strip()
    first = (text.split() or [""])[0]
    if first not in KINDS:
        raise ValueError(f"Start with one of: {', '.join(KINDS)} (no title block or settings before it).")
    if len(text) > MAX_SOURCE:
        raise ValueError("The diagram is too big to be readable. Show 6 to 12 parts.")
    if "%%{" in text or re.search(r"(?im)^\s*(click|href|link|links|callback)\s", text) or re.search(r"(?i)<\s*(script|img|iframe|a)\b|javascript:", text):
        raise ValueError("No settings (%%{...}%%), clicks, links or HTML in a diagram: only parts and arrows. <br/> is fine.")
    return text, KINDS[first]


def parts(source: str) -> set[str]:
    """The names shown in the boxes (and the people of a sequence)."""
    found = re.findall(r"\w[\[({]+[/\\>]?\"?([^\"\[\](){}|]+?)\"?[/\\]?[\])}]+", source)
    found += re.findall(r"(?m)^\s*(?:participant|actor)\s+(?:\w+\s+as\s+)?(.+)$", source)
    return {" ".join(re.sub(r"<br\s*/?>", " ", f).split()) for f in found if f.strip()}


def page(source: str, nonce: str) -> str:
    """The page that draws one diagram. It tells the window whether it worked; it can reach nothing else."""
    data = json.dumps(source).replace("<", "\\u003c")
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>Diagram</title><style>
body{{margin:0;font:14px 'Segoe UI',sans-serif;background:#fff;color:#1b1f24}}
#bar{{position:fixed;top:8px;right:8px;display:flex;gap:4px}}#bar button{{font:inherit;padding:3px 10px;border:1px solid #ced4da;border-radius:8px;background:#fff;cursor:pointer}}
#d{{padding:12px;box-sizing:border-box;min-height:100vh;display:flex;justify-content:safe center;align-items:safe center}}#d svg{{height:auto;flex:none}}</style></head>
<body data-state="drawing"><div id="d" role="img" aria-label="Diagram"></div>
<div id="bar"><button id="minus" title="Smaller">&minus;</button><button id="fit" title="Fit the window">Fit</button><button id="plus" title="Bigger">+</button></div>
<script nonce="{nonce}">{MERMAID.read_text(encoding="utf-8")}</script>
<script nonce="{nonce}">
const source = {data}, box = document.getElementById('d');
let w = 0, h = 0, k = 1;
const show = () => {{ const s = box.querySelector('svg'); if (s) s.style.width = Math.round(w * k) + 'px'; }};
const fit = () => {{ k = Math.min(1.6, (innerWidth - 28) / w, (innerHeight - 28) / h); show(); }};
const done = (ok, error) => {{ document.body.dataset.state = ok ? 'ok' : 'error'; document.body.dataset.error = error || '';
  if (!ok) box.textContent = 'This diagram could not be drawn.';
  if (parent !== window) parent.postMessage({{kind: 'aiteam-diagram', ok, error: error || ''}}, '*'); }};
document.getElementById('plus').onclick = () => {{ k *= 1.25; show(); }};
document.getElementById('minus').onclick = () => {{ k /= 1.25; show(); }};
document.getElementById('fit').onclick = fit; addEventListener('resize', () => w && fit());
(async () => {{ try {{
  mermaid.initialize({{startOnLoad: false, securityLevel: 'strict', theme: 'neutral', fontFamily: 'Segoe UI, sans-serif', suppressErrorRendering: true}});
  const {{svg}} = await mermaid.render('g', source); box.innerHTML = svg;
  const s = box.querySelector('svg'), v = s.viewBox.baseVal; w = v && v.width || s.getBoundingClientRect().width; h = v && v.height || s.getBoundingClientRect().height;
  s.style.maxWidth = 'none'; fit(); done(true);
}} catch (e) {{ done(false, String(e && e.message || e).slice(0, 600)); }} }})();
</script></body></html>"""


def csp(nonce: str) -> str:
    return (f"sandbox allow-scripts; default-src 'none'; script-src 'nonce-{nonce}'; style-src 'unsafe-inline'; "
            "img-src data:; font-src data:")


def draws(source: str) -> tuple[bool | None, str]:
    """Draw it once in a hidden browser: (True/False, the error). None: no browser here, the window will tell."""
    browser = winhelpers.find_headless_browser()
    if not browser:
        return None, ""
    with tempfile.TemporaryDirectory(prefix="aiteam-diagram-", ignore_cleanup_errors=True) as t:
        f = Path(t) / "d.html"
        f.write_text(page(source, secrets.token_urlsafe(12)), encoding="utf-8")
        try:
            r = subprocess.run([browser, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
                                f"--user-data-dir={Path(t) / 'profile'}", "--virtual-time-budget=8000", "--dump-dom", f.as_uri()],
                               capture_output=True, timeout=45, creationflags=winhelpers.NO_WINDOW)
        except (OSError, subprocess.SubprocessError):
            return None, ""
    dom = r.stdout.decode("utf-8", errors="replace")
    m = re.search(r'<body data-state="(\w+)"(?: data-error="([^"]*)")?', dom)
    if not m or m.group(1) == "drawing":
        return None, ""
    return m.group(1) == "ok", html.unescape(m.group(2) or "")


def record(slug: str, title: str, topic: str, source: str, question: str = "") -> dict:
    """Check a diagram, draw it once, save it in the project and list it. Returns the stored entry."""
    text, kind = clean(source)
    ok, error = draws(text)
    if ok is False:
        raise ValueError(f"Mermaid could not draw it: {error}. Fix the text and call record_diagram again.")
    folder = projects.project_dir(slug).resolve()
    topic = re.sub(r"[^a-z0-9-]+", "-", str(topic or kind).lower()).strip("-")[:40] or "diagram"
    before = [d for d in items(slug) if d["topic"] == topic]
    n = len(before) + 1
    while (folder / FOLDER / f"{topic}-v{n}.mmd").exists():
        n += 1
    f = folder / FOLDER / f"{topic}-v{n}.mmd"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(text + "\n", encoding="utf-8")
    cur = iterations.current(slug)
    done = [it for it in iterations.load(slug) if it.get("status") == "done"]
    entry = {"id": uuid.uuid4().hex[:10], "title": " ".join(str(title).split())[:120] or topic, "topic": topic, "kind": kind,
             "source": f.relative_to(folder).as_posix(), "question": str(question)[:500], "created": time.time(),
             "iteration": (cur or (done[-1] if done else {})).get("n"), "added": [], "removed": []}
    if before and before[-1].get("source"):
        try:
            old, new = parts(_inside(slug, before[-1]["source"]).read_text(encoding="utf-8")), parts(text)
            entry.update(added=sorted(new - old)[:12], removed=sorted(old - new)[:12])
        except (ValueError, OSError):
            pass  # the earlier version is gone: nothing to compare, the new diagram still counts
    projects.update(slug, diagrams=items(slug) + [entry])
    return entry


def view(slug: str, diagram_id: str, which: str = "html") -> tuple[bytes, str]:
    """(page, its security policy). Diagrams from 1.x are finished pages and open as they are."""
    d = next((x for x in items(slug) if x["id"] == diagram_id), None)
    if d and d.get("source") and which == "html":
        nonce = secrets.token_urlsafe(12)
        return page(_inside(slug, d["source"]).read_text(encoding="utf-8"), nonce).encode("utf-8"), csp(nonce)
    if not d or not d.get(which):
        raise KeyError(diagram_id)
    return _inside(slug, d[which]).read_bytes(), ("sandbox allow-scripts; default-src 'none'; script-src 'unsafe-inline'; "
                                                  "style-src 'unsafe-inline'; img-src data:; font-src data:")
