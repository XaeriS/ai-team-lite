"""Real proof (V2-3, V2-4, V2-5): the hard part first, and "done" means a real run somebody can open.

- The hard part: the riskiest capability of a project, proven on this PC with real data before anything else is built.
  Its state lives in the project file ("hard_part") and in reports/HARD_PART.md.
- Proof records: reports/proof/<requirement>/<date>/ with the output files, the inputs, the run's log and proof.json
  (what was run, the result, the AI's verdict, the owner's verdict). They stay on this PC: they can hold the owner's own
  photos and files, so they are kept out of Git.
- The app checks what it can by itself: the files exist, are fresh, are not test files, and somebody opened them.
Passing tests are extra protection; they never prove a requirement on their own.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import time
import uuid
from pathlib import Path

from . import iterations, paths, policy, projects, safefile, settings, testrun

PROOF = Path("reports") / "proof"
EXPERIMENTS = "experiments"      # the only place code may be written while the hard part is being proven
HARD = "hard-part"
PICTURES = {".png", ".jpg", ".jpeg", ".gif", ".webp"}
READABLE = PICTURES | {".txt", ".md", ".csv", ".json", ".log", ".html", ".xml", ".pdf", ".svg", ".tsv", ".yaml", ".yml"}
MAX_COPY = 50_000_000            # a bigger file is named in the record, not copied
MAX_FILES = 20
CODE = {".py", ".pyw", ".js", ".mjs", ".cjs", ".ts", ".jsx", ".tsx", ".vue", ".svelte", ".html", ".css", ".cs", ".java", ".kt",
        ".go", ".rs", ".c", ".cpp", ".h", ".hpp", ".ps1", ".bat", ".cmd", ".sh", ".sql"}
NOT_THE_PROGRAM = {"tests", "test", EXPERIMENTS, "reports", "inputs"}
MEETS = ("yes", "partly", "no")
SETTLED = ("proven", "none")     # the core is proven, or the owner agreed there is no hard part


# ---------------------------------------------------------------------------- the hard part (V2-3, V2-5)
def hard_part(slug: str) -> dict:
    return dict((projects.load(slug) or {}).get("hard_part") or {})


def save_hard_part(slug: str, **changes) -> dict:
    hp = {**hard_part(slug), **changes, "updated": time.time()}
    projects.update(slug, hard_part=hp)
    _write_hard_part(slug, hp)
    return hp


def proving(slug: str) -> bool:
    """The owner agreed to prove the hard part: experiments may be built before there is a plan."""
    return hard_part(slug).get("status") == "proving"


SHOW_AFTER = 2 * 3600   # iteration 9, live: a third round of hours began without the owner seeing the second


def show_first(slug: str) -> str:
    """After hours on the hard part: why another round waits until the owner has seen what there is. Said once per goal,
    so a team with nothing to show yet is not stuck."""
    hp = hard_part(slug)
    if hp.get("status") != "proving" or hp.get("show_first") or time.time() - (hp.get("started") or time.time()) < SHOW_AFTER:
        return ""
    save_hard_part(slug, show_first=True)
    hours = (time.time() - hp["started"]) / 3600
    return (f"The user agreed to this proof {hours:.0f} hours ago and has seen no result yet. Another round costs them time and "
            "usage, so it is their decision: open the best results there are and call show_hard_part_result (\"partly\" is fine), "
            "with one more round as an alternative and its cost in hours. Only when there is nothing to look at yet: tell the "
            "user so in two sentences, then start the worker again.")


def core_open(slug: str) -> bool:
    """V2-5: the core goal is not proven, so nothing new is planned around it."""
    return bool(settings.load().get("hard_part_first", True)) and hard_part(slug).get("status") not in SETTLED


def blocked(slug: str) -> str:
    """Why the architecture or a plan has to wait, or "" when it may go on."""
    if not core_open(slug):
        return ""
    hp = hard_part(slug)
    status = hp.get("status")
    if status == "overruled":    # the owner chose to go on without the proof
        return ""
    if status == "proving":
        return (f"The hard part is not proven yet: {hp.get('what')}. Finish the experiment in {EXPERIMENTS}/ with real "
                "data, open the results yourself, then call show_hard_part_result so the user decides.")
    if status == "stopped":
        return ("The user stopped this project after the hard-part proof. Do not plan anything. If they want to continue, "
                "agree on a new goal and call name_hard_part again.")
    return ("Hard part first: name the riskiest capability this project depends on with name_hard_part (or say with "
            "needed=false why there is none), and prove it with real data before anything else.")


STATUS_WORDS = {"proving": "being proven", "proven": "proven", "none": "no hard part (agreed with the user)",
                "overruled": "NOT proven: the user chose to go on anyway", "changing": "the goal is being changed",
                "stopped": "stopped by the user"}


def hard_part_note(slug: str) -> str:
    hp = hard_part(slug)
    if not hp:
        return "not named yet"
    return f"{hp.get('what') or '-'} [{STATUS_WORDS.get(hp.get('status'), hp.get('status'))}]"


def _write_hard_part(slug: str, hp: dict) -> None:
    lines = ["# The hard part", "", f"**What:** {hp.get('what') or '-'}", "", f"**Why it is the riskiest:** {hp.get('why') or '-'}", "",
             f"**It is proven when:** {hp.get('check') or '-'}", "",
             f"**Where it stands:** {STATUS_WORDS.get(hp.get('status'), hp.get('status') or '-')}"]
    for i, r in enumerate(hp.get("rounds") or [], 1):
        lines += ["", f"## Attempt {i} ({time.strftime('%Y-%m-%d', time.localtime(r.get('time') or 0))}): {r.get('outcome')}", "",
                  f"- What was run: {r.get('what_was_run')}", f"- Result: {r.get('result')}"]
        lines += [f"- Measured: {m}" for m in r.get("measures") or []]
        lines += [f"- Alternative: {a['option']}" + (f" (cost: {a['cost']})" if a.get("cost") else "")
                  + (f" (privacy: {a['privacy']})" if a.get("privacy") else "") for a in r.get("alternatives") or []]
        lines.append(f"- The user decided: {r.get('decision') or '-'}" + (f" (\"{r['note']}\")" if r.get("note") else ""))
        lines.append(f"- Files: {r.get('folder')}")
    f = projects.project_dir(slug) / "reports" / "HARD_PART.md"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text("\n".join(lines) + "\n", encoding="utf-8")


def normalize_alternatives(raw) -> list[dict]:
    out = []
    for a in raw if isinstance(raw, list) else []:
        a = a if isinstance(a, dict) else {"option": a}
        if str(a.get("option") or "").strip():
            out.append({k: _line(a.get(k), 400) for k in ("option", "cost", "privacy")})
    return out[:6]


# ---------------------------------------------------------------------------- V2-5: parked ideas
def park(slug: str, title: str, why: str = "") -> list[dict]:
    items = list((projects.load(slug) or {}).get("parked") or [])
    title = _line(title, 200)
    if title and title.lower() not in {i["title"].lower() for i in items}:
        items.append({"title": title, "why": _line(why, 500), "time": time.time()})
        projects.update(slug, parked=items)
        f = projects.project_dir(slug) / "reports" / "PARKED.md"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("# Parked until the hard part is proven\n\n" + "\n".join(
            f"- **{i['title']}**" + (f": {i['why']}" if i["why"] else "") for i in items) + "\n", encoding="utf-8")
    return items


def parked(slug: str) -> list[dict]:
    return list((projects.load(slug) or {}).get("parked") or [])


# ---------------------------------------------------------------------------- real runs, made by the app itself
def _runs_dir(slug: str) -> Path:
    return projects.project_dir(slug) / projects.META / "runs"


def run_refusal(command: str, folder: Path) -> str:
    """A real run is the project's own program, one plain command. '' = fine."""
    flat = (command or "").replace("\\", "/").lower()
    if not policy.is_plain_app_start(command) or policy._abs_paths_outside(command, [str(folder), *paths.python_homes()]):
        return ("command must be one plain start of the project's own program, with real inputs from the project folder, "
                "for example: .venv\\Scripts\\python.exe main.py inputs/photo.jpg (no quotes, pipes or chaining). "
                "For a window or a web page use take_screenshot and pass the picture to record_proof as evidence.")
    if re.search(r"(^|[\s/])(tests?/|test_|conftest)", flat):
        return "That is a test, not a real run. Run the app itself the way the user would."
    return ""


def real_run(slug: str, command: str, minutes: float = 5) -> dict:
    """Run the project's program and keep what it printed. Returns the run record (with the files it made)."""
    folder = projects.project_dir(slug)
    started = time.time()
    ok, output = testrun.run(command.strip(), folder, int(max(1, min(60, minutes or 5)) * 60))
    made = []
    for f in _project_files(folder):
        try:
            if f.stat().st_mtime >= started - 1:
                made.append(f.relative_to(folder).as_posix())
        except OSError:
            continue
    run = {"id": time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:4], "command": command.strip(), "ok": ok, "time": started,
           "seconds": round(time.time() - started, 1), "output": output.replace("Tests timed out", "The run timed out"),
           "made": made[:MAX_FILES]}
    safefile.write_json(_runs_dir(slug) / f"{run['id']}.json", run)
    return run


def _project_files(folder: Path):
    for base, dirs, names in os.walk(folder):
        here = Path(base)
        dirs[:] = [d for d in dirs if d not in testrun.SKIP_DIRS and (here / d).relative_to(folder) != PROOF]
        yield from (here / n for n in names)


def load_run(slug: str, run_id: str) -> dict | None:
    if not re.fullmatch(r"[0-9a-f-]{8,40}", str(run_id or "")):
        return None
    data = safefile.read_json(_runs_dir(slug) / f"{run_id}.json", None)
    return data if isinstance(data, dict) else None


# ---------------------------------------------------------------------------- proof records (V2-4)
def _line(v, limit: int) -> str:
    return " ".join(str(v or "").split())[:limit]


def as_list(raw) -> list[str]:
    if isinstance(raw, str):
        try:
            data = json.loads(raw)
            raw = data if isinstance(data, list) else [raw]
        except ValueError:
            raw = re.split(r"[\n,;]+", raw)
    return [str(x).strip() for x in raw or [] if str(x).strip()][:MAX_FILES]


def file_key(path: Path) -> str:
    return str(path.resolve()).lower()


def check_evidence(slug: str, evidence: list[str], looked: dict, since: float) -> tuple[list[Path], list[str]]:
    """The evidence files, and what is wrong with them. looked: file -> when an agent last opened it."""
    folder = projects.project_dir(slug).resolve()
    files, problems = [], []
    for name in evidence:
        f = (folder / name).resolve()
        if folder not in f.parents or not f.is_file():
            problems.append(f"{name}: there is no such file in the project folder.")
            continue
        st = f.stat()
        if "tests" in f.relative_to(folder).parts[:-1]:
            problems.append(f"{name}: a file from the tests folder is not the result of a real run.")
        elif not st.st_size:
            problems.append(f"{name}: the file is empty.")
        elif st.st_mtime < since - 1:
            problems.append(f"{name}: the file is older than this work. Run it again now and use the new result.")
        elif f.suffix.lower() in READABLE and looked.get(file_key(f), 0) < st.st_mtime - 1:
            problems.append(f"{name}: nobody has looked at it. Open it with the Read tool (it shows pictures too), judge "
                            "what you really see, then record the proof.")
        else:
            files.append(f)
    return files, problems


def _copy(files: list[Path], folder: Path, dest: Path) -> list[dict]:
    out, names = [], set()
    for f in files:
        name = f.name
        while name.lower() in names:
            name = f"{Path(name).stem}-{len(names)}{f.suffix}"
        names.add(name.lower())
        row = {"name": name, "from": f.relative_to(folder).as_posix(), "bytes": f.stat().st_size,
               "picture": f.suffix.lower() in PICTURES}
        if row["bytes"] <= MAX_COPY:
            dest.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, dest / name)
            row["file"] = (dest / name).relative_to(folder).as_posix()
        out.append(row)
    return out


def write(slug: str, key: str, files: list[Path], runs: list[dict], inputs: list[str], data: dict) -> dict:
    """Save one proof record under reports/proof/<key>/<date>/."""
    folder = projects.project_dir(slug).resolve()
    projects.exclude_meta(folder)     # the owner's own files stay on this PC
    rid = time.strftime("%Y%m%d-%H%M%S")
    dest = folder / PROOF / key / rid
    while dest.exists():
        rid += "x"
        dest = folder / PROOF / key / rid
    dest.mkdir(parents=True)
    given = [(folder / i).resolve() for i in inputs]
    kept_runs = []
    for i, r in enumerate(runs, 1):
        (dest / f"run-{i}.log").write_text(f"$ {r['command']}\n\n{r['output']}", encoding="utf-8")
        kept_runs.append({"command": r["command"], "ok": r["ok"], "seconds": r["seconds"], "log": f"run-{i}.log",
                          "output": r["output"].strip()[-1500:]})
    rec = {"id": rid, "key": key, "time": time.time(), **data, "runs": kept_runs, "evidence": _copy(files, folder, dest),
           "inputs": _copy([f for f in given if folder in f.parents and f.is_file()], folder, dest / "inputs"),
           "folder": dest.relative_to(folder).as_posix(), "owner": None}
    safefile.write_json(dest / "proof.json", rec)
    return rec


def records(slug: str, key: str) -> list[dict]:
    """Every record of one requirement, oldest first."""
    out = []
    for f in (projects.project_dir(slug) / PROOF / key).glob("*/proof.json"):
        rec = safefile.read_json(f, None)
        if isinstance(rec, dict) and rec.get("time"):
            out.append(rec)
    return sorted(out, key=lambda r: r["time"])


def _words(text: str) -> str:
    return " ".join(re.sub(r"[\W_]+", " ", text or "").lower().split())


def code_changed(slug: str) -> float:
    """When the program itself last changed (not its tests, experiments, reports, or files a real run produced)."""
    folder = projects.project_dir(slug)
    runs = [r for f in _runs_dir(slug).glob("*.json") if isinstance(r := safefile.read_json(f, None), dict)]
    spans = {}
    for r in runs:
        for name in r.get("made") or []:
            spans.setdefault(name, []).append((r.get("time") or 0, (r.get("time") or 0) + (r.get("seconds") or 0) + 1))
    newest = 0.0
    for f in _project_files(folder):
        rel = f.relative_to(folder)
        if f.suffix.lower() not in CODE or rel.parts[0] in NOT_THE_PROGRAM or f.name.startswith(("test_", "conftest")):
            continue
        try:
            t = f.stat().st_mtime
        except OSError:
            continue
        if not any(a <= t <= b for a, b in spans.get(rel.as_posix(), [])):
            newest = max(newest, t)
    return newest


def judge(rec: dict | None, text: str, started: float | None) -> tuple[bool, str]:
    """(is the requirement proven for real, why not)."""
    if not rec:
        return False, "no real run was recorded"
    owner = (rec.get("owner") or {}).get("verdict")
    if owner == "no":
        return False, "you said the result is not good enough"
    if rec.get("meets") != "yes":
        return False, "the real run does not meet it yet"
    if started and rec["time"] < started:
        return False, "the proof is older than the latest work on it"
    if text and rec.get("requirement_text") and _words(rec["requirement_text"]) != _words(text):
        return False, "the requirement changed after the proof"
    return True, ""


def latest(slug: str, rid: str, text: str = "", started: float | None = None) -> dict:
    """For the requirements list: {real, why_not, record}."""
    recs = records(slug, rid)
    ok, why = judge(recs[-1] if recs else None, text, started)
    return {"real": ok, "why_not": why, "record": recs[-1] if recs else None}


def missing(slug: str, n: int) -> list[str]:
    """Requirements of iteration n without a valid real proof (blocks saving the iteration)."""
    from . import tracking
    it = iterations.find(iterations.load(slug), n)
    if not it or it.get("kind") == "cleanup" or not settings.load().get("real_proof", True):
        return []
    texts = tracking.parse_requirements(projects.read_doc(slug, "REQUIREMENTS.md"))
    out, changed = [], code_changed(slug)
    for rid in it.get("requirements") or []:
        rid = str(rid).strip().upper()
        if re.fullmatch(r"REQ-\d+", rid):
            r = latest(slug, rid, texts.get(rid, ""), it.get("started"))
            if not r["real"]:
                out.append(f"{rid}: {r['why_not']}")
            elif r["record"]["time"] < changed:
                out.append(f"{rid}: the program changed after this proof; run it again and record what you see now")
    return out


def _record(slug: str, key: str, rec_id: str) -> dict | None:
    return next((r for r in records(slug, key) if r["id"] == rec_id), None)


def _write(slug: str, rec: dict) -> None:
    safefile.write_json(projects.project_dir(slug) / rec["folder"] / "proof.json", rec)


def amend(slug: str, key: str, rec_id: str, **changes) -> dict | None:
    rec = _record(slug, key, rec_id)
    if rec:
        rec.update(changes)
        _write(slug, rec)
    return rec


def council_overruled(slug: str, key: str, rec_id: str, good: bool, reason: str) -> bool:
    """V2-7: the chairman decided after the council's vote; that decision counts for the proof."""
    rec = _record(slug, key, rec_id)
    if not rec or not rec.get("council"):
        return False
    rec.update(meets="yes" if good else "partly", council={**rec["council"], "decision": "good enough" if good else "not good enough",
                                                          "reason": _line(reason, 500)})
    _write(slug, rec)
    return True


NOTE_MAX = 4000   # iteration 9: at 500 the owner's own words reached the team cut in the middle of a word


def owner_verdict(slug: str, key: str, rec_id: str, verdict: str, note: str = "") -> dict:
    if verdict not in ("yes", "no"):
        raise ValueError("The answer must be yes or no.")
    rec = _record(slug, key, rec_id)
    if not rec:
        raise ValueError("This proof was not found.")
    rec["owner"] = {"verdict": verdict, "note": _line(note, NOTE_MAX), "time": time.time()}
    _write(slug, rec)
    return rec
