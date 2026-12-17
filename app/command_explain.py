"""CR-13: one plain sentence, one risk level and one reason for THIS exact shell command.

The command is cut into its parts (quote-aware, at ; | && and new lines); each part is described from the patterns
the policy already knows. Anything not recognised is said to be not understood and is never a false "low".
What is risky for the whole PC is checked on the whole command first, before it is cut into parts.
"""
from __future__ import annotations

import re

from . import policy, shellcheck

LOW, MEDIUM, HIGH = "low", "medium", "high"
_ORDER = {LOW: 0, MEDIUM: 1, HIGH: 2}
LONG = 500
OBFUSCATED = re.compile(r"(?i)-e(nc|ncodedcommand)?\b\s+[A-Za-z0-9+/=]{12,}|FromBase64String|\bbase64\b|\biex\b|"
                        r"Invoke-Expression|\$\(|"
                        r"\b(?:powershell|pwsh)(?:\.exe)?\b[^\n]*?\s-e(?:c|n|nc|ncodedcommand)?\b")   # F-16: -ec -en -enc -e
FILTERS = {"select-string", "findstr", "grep", "where-object", "where", "select-object", "sort-object", "sort",
           "measure-object", "out-string", "head", "tail", "more", "select", "sls", "format-table", "ft"}
READERS = {"get-childitem", "dir", "ls", "gci", "cat", "type", "get-content", "gc", "echo", "write-output",
           "write-host", "pwd", "get-location", "test-path", "get-item", "which", "get-command", "findstr"}
DELETERS = {"remove-item", "ri", "rm", "del", "erase", "rmdir", "rd"}
COPIERS = {"copy", "cp", "copy-item", "cpi", "xcopy", "robocopy"}
MOVERS = {"move", "mv", "move-item", "mi", "ren", "rename", "rename-item", "rni"}
MAKERS = {"mkdir", "md", "new-item", "ni", "touch"}
WRITERS = {"set-content", "sc", "add-content", "ac", "out-file", "tee"}
INSTALLERS = {"winget", "choco", "scoop", "msiexec"}
DOWNLOADERS = {"curl", "wget", "iwr", "invoke-webrequest", "irm", "invoke-restmethod", "start-bitstransfer"}
STARTERS = {"start-process", "saps", "start"}
SHELLS = {"bash", "sh", "powershell", "pwsh", "cmd", "node", "wscript", "cscript"}
PY_FAMILY = {"python", "python3", "pythonw", "py", "pip", "pip3", "pytest"}
# `$name = value`: harmless only when the value is a plain literal or another variable
ASSIGN = re.compile(r"(?is)^\$\{?(?:env:)?\w+\}?\s*=(?!=)\s*(.*)$")
ENV_STEERS = re.compile(r"(?i)^\$\{?env:(?:GIT_\w*|PATH|PATHEXT|COMSPEC|PYTHONSTARTUP|PYTHONHOME|NODE_OPTIONS|PSModulePath)\}?\s*=(?!=)")
LITERAL = re.compile(r"""(?ix)^(?:"[^"]*"?|'[^']*'?|-?\d+(?:\.\d+)?|\$(?:true|false|null)|\$[\w:]+|@\(\s*\)|@\{\s*\})$""")
# places outside the project that are not written as a drive path (C:\...)
SPECIAL_PLACE = re.compile(r"(?i)^(?:\\|~(?=$|[\\/])|\$home\b|\$\{?env:|%\w+%|/$|//|/[^/\s]+/)")
VENV_TOOL = re.compile(r"(?i)(?:^|[\\/])\.?venv[\\/](?:scripts|bin)[\\/][^\\/]+$")
PY_RUN = r"(?i)^(?:python3?|pythonw|py)\s+(?:-3(?:\.\d+)?\s+)?-m\s+"


def _segments(cmd: str) -> list[str]:
    out, cur, quote = [], [], ""
    i = depth = 0
    nest = cmd.count("(") == cmd.count(")") and cmd.count("{") == cmd.count("}")   # F-13: keep ( ) { } groups whole
    while i < len(cmd):
        c = cmd[i]
        if quote:
            cur.append(c)
            quote = "" if c == quote else quote
        elif nest and c in "({":
            depth += 1
            cur.append(c)
        elif nest and c in ")}":
            depth = max(0, depth - 1)
            cur.append(c)
        elif depth and c in ";|&\n":
            cur.append(c)
        elif c in "\"'":
            quote = c
            cur.append(c)
        elif c == "&" and cur and cur[-1] in "<>":   # 2>&1 is a redirection, not a new command
            cur.append(c)
        elif c in ";|&\n":
            out.append("".join(cur))
            cur = []
            while i + 1 < len(cmd) and cmd[i + 1] in "&|":
                i += 1
        else:
            cur.append(c)
        i += 1
    out.append("".join(cur))
    return [s.strip() for s in out if s.strip()]


def _args(tokens: list[str]) -> list[str]:
    return [t.strip("\"'") for t in tokens if not t.startswith("-") and not (len(t) == 2 and t[0] == "/")]


def _pip_packages(tokens: list[str]) -> str:
    i = next((k for k, t in enumerate(tokens) if t.lower() == "install"), -1)
    pk = [t.strip("\"'") for t in tokens[i + 1:] if not t.startswith("-")]
    return ", ".join(pk[:4]) if pk else "the packages listed by the project"


def _norm(p: str) -> str:
    return p.replace("\\", "/").lower().rstrip("/")


def _trusted_path(first: str, name: str, roots: list[str]) -> bool:
    """A program named with a path is only taken at its word for the project's own .venv tools or the Python
    shipped in one of the other safe places (AI Team Lite's own folder); `.\\git` may be any planted program."""
    if name not in PY_FAMILY:
        return False
    if VENV_TOOL.search(first):
        return True
    p = _norm(first)
    project = _norm(roots[0]) if roots else ""
    return bool(re.match(r"^[a-z]:/", p)) and not (project and p.startswith(project + "/")) and any(
        p.startswith(_norm(r) + "/") for r in roots[1:] if r)


def _git(tokens: list[str]) -> tuple[str, str, str, bool]:
    i = 1
    while i < len(tokens) and tokens[i].startswith("-"):   # git -C dir / -c key=value come before the action
        if tokens[i] in ("-c", "--config-env") or tokens[i].lower().startswith(("--config-env=", "--exec-path")):
            return ("runs git with a setting given on the command line", MEDIUM,
                    "such a setting can make git run a program of its own", True)   # F-14: core.fsmonitor=evil.exe
        i += 2 if tokens[i] == "-C" else 1
    if i >= len(tokens):
        return "runs git", MEDIUM, "the app does not know this git action", True
    sub = tokens[i].lower()
    known = {
        "status": ("lists the files git sees as changed (modified, added or deleted)", LOW, "it only looks", False),
        "diff": ("shows what changed in the files, using git", LOW, "it only looks", False),
        "log": ("shows the project's saved history, using git", LOW, "it only looks", False),
        "add": ("marks the changed files to be saved by git", LOW, "it only adds to the project's history", True),
        "init": ("starts a git history for the project", LOW, "it only adds a hidden folder in the project", True),
        "commit": ("saves a snapshot of the project in git", LOW, "a snapshot can be undone", True),
        "push": ("uploads the project to GitHub", HIGH, "the code is sent online, where others may see it", True),
        "reset": ("throws away changes in the project, using git", HIGH, "uncommitted work can be lost", True),
        "clean": ("throws away changes in the project, using git", HIGH, "uncommitted work can be lost", True),
        "checkout": ("switches or throws away changes in the project, using git", HIGH,
                     "uncommitted work can be lost", True),
        "restore": ("throws away changes in the project, using git", HIGH, "uncommitted work can be lost", True),
    }
    if policy.RISKY.search("git " + " ".join(tokens[i:])):
        s = known[sub][0] if sub in known else f"changes where git sends the project (git {sub})"
        return s, HIGH, "it publishes the project online or changes where it is published", True
    if sub in known:
        return known[sub]
    return f"runs git {sub}", MEDIUM, "the app does not know this git action", True


_DOES_THINGS = (DELETERS | COPIERS | MOVERS | MAKERS | WRITERS | INSTALLERS | DOWNLOADERS | STARTERS | SHELLS
                | PY_FAMILY | {"git", "npm", "npx", "iex", "invoke-expression"})
_NESTED = re.compile(r"\{([^{}]*)\}|\(([^()]*)\)")


def _nested(seg: str, roots: list[str]) -> tuple[str, str, str, bool] | None:
    """Rate every command that hides inside { } or ( ) of a filter/reader; None when nothing hides there."""
    worst = None
    text = seg
    while True:   # innermost groups first, so groups inside groups are seen too
        groups = _NESTED.findall(text)
        if not groups:
            break
        for g in groups:
            toks = (g[0] or g[1]).split()
            for k, t in enumerate(toks):
                n = t.lower()
                n = n[:-4] if n.endswith(".exe") else n
                if n in _DOES_THINGS or (re.fullmatch(r"[A-Za-z]+-[A-Za-z]+", t) and n not in FILTERS | READERS):
                    p = _part(" ".join(toks[k:]), roots)
                    p = (p[0], p[1] if _ORDER[p[1]] >= 1 else MEDIUM, p[2], True)
                    if worst is None or _ORDER[p[1]] > _ORDER[worst[1]]:
                        worst = p
        nxt = _NESTED.sub(" ", text)
        if nxt == text:
            break
        text = nxt
    return worst


def _part(seg: str, roots: list[str]) -> tuple[str, str, str, bool]:
    """(sentence part, risk, reason, writes) for one part of the command."""
    m = ASSIGN.match(seg)
    if m:
        if ENV_STEERS.match(seg):   # F-14: GIT_* / PATH decide which program a later command really starts
            return "changes a setting that decides which program later commands run", MEDIUM, \
                "a later command could start a different program than it names", True
        rhs = m.group(1).strip()
        if not rhs or LITERAL.match(rhs):
            return "keeps a temporary value for the next step", LOW, "it only stores a value while the command runs", False
        return _part(rhs, roots)   # the value comes from running something: rate that
    tokens = re.findall(r"\"[^\"]*\"|'[^']*'|\S+", seg)
    first = tokens[0].strip("\"'").lstrip("(") if tokens else ""
    name = re.split(r"[\\/]", first)[-1].lower()
    name = name[:-4] if name.endswith(".exe") else name
    if (re.search(r"[\\/]", first) or first.startswith(".")) and not _trusted_path(first, name, roots):
        return f"runs the program {first}, which the app does not know", MEDIUM, \
            "a program given by its file path could do anything with your user rights", True
    w = name
    pos = _args(tokens[1:])
    norm = " ".join([w] + tokens[1:])
    has_flag = lambda *n: any(t.lower().lstrip("-/") in n and t[0] in "-/" for t in tokens[1:])
    if w == "git" and len(tokens) > 1:
        return _git(tokens)
    if w in DELETERS:
        what = ", ".join(pos[:3]) or "the given files"
        more = " and everything inside" if has_flag("recurse", "r", "s", "rf", "fr") else ""
        return f"deletes {what}{more}", MEDIUM, "files not saved in a checkpoint cannot be recovered", True
    if w in INSTALLERS or policy.RISKY.search(seg):
        return "installs or changes software or settings on this PC", HIGH, "it changes the whole PC, not just the project", True
    if re.search(r"(?i)\bpip3?\s+install\b|-m\s+pip\s+install\b", norm):
        return f"installs the Python package {_pip_packages(tokens)}", MEDIUM, "it downloads code from the internet", True
    if w in ("npm", "npx") and len(tokens) > 1 and tokens[1].lower() in ("i", "install", "add", "ci"):
        return f"installs JavaScript packages ({', '.join(pos[1:4]) or 'listed by the project'})", MEDIUM, \
            "it downloads code from the internet", True
    if w in DOWNLOADERS:
        saves = has_flag("outfile", "o", "output", "destination") or w in ("wget", "start-bitstransfer")
        return f"downloads {pos[0] if pos else 'something'} from the internet" + (" and saves it" if saves else ""), \
            MEDIUM, "what comes from the internet can be harmful", saves
    if w in STARTERS and pos:
        return f"starts the program {pos[0]}", MEDIUM, "a program runs with your user rights", True
    if w in SHELLS:
        return f"runs a script with {w}" + (f" ({pos[0]})" if pos else ""), MEDIUM, \
            "the app cannot see what the script does", True
    if re.match(PY_RUN + r"venv\b", norm):
        return "creates the project's private Python environment (.venv)", LOW, "it only adds a folder in the project", True
    if w in ("pytest", "unittest") or re.match(PY_RUN + r"(?:pytest|unittest)\b", norm):
        return "runs the project's automatic tests", LOW, "it only runs the project's own code", False
    if w in ("python", "python3", "py", "pythonw") and pos:
        return f"runs the Python program {pos[0]}", MEDIUM, "a program runs with your user rights", True
    if w in COPIERS and pos:
        return f"copies {pos[0]}" + (f" to {pos[1]}" if len(pos) > 1 else ""), MEDIUM, "files may end up in another place", True
    if w in MOVERS and pos:
        return f"moves or renames {pos[0]}" + (f" to {pos[1]}" if len(pos) > 1 else ""), MEDIUM, \
            "files may end up in another place", True
    if w in MAKERS and pos:
        return f"creates {', '.join(pos[:3])}", LOW, "it only adds something", True
    if w in WRITERS:
        return f"writes into {pos[0] if pos else 'a file'}", MEDIUM, "the old content of a file can be replaced", True
    if w in FILTERS or w in READERS:
        inner = _nested(seg, roots)   # F-13: a command inside { } or ( ) is rated too, not hidden behind the first word
        if inner:
            return inner
    if w in ("select-string", "sls", "findstr", "grep") and pos:
        return f"keeps only the lines that match {pos[0]}", LOW, "it only looks", False
    if w in FILTERS:
        return "filters the result", LOW, "it only looks", False
    if w in READERS:
        return "shows files or text" + (f" ({pos[0]})" if pos else ""), LOW, "it only looks", False
    return "runs something the app could not understand", MEDIUM, "the app does not know this action", True


def _special_places(cmd: str) -> list[str]:
    """UNC shares, ~, $HOME, $env:..., %VAR% and root paths (\\Users, /etc/x): all outside the project."""
    cmd = re.sub(r"(?i)(^|[;&|\n]\s*)\$\{?env:\w+\}?\s*=(?!=)", r"\1", cmd)   # setting $env:X for this run only
    toks = re.findall(r"\"[^\"]*\"|'[^']*'|[^\s;|&<>()=,\"']+", cmd)
    return [t.strip("\"'") for t in toks if SPECIAL_PLACE.match(t.strip("\"'"))]


def _risky_reason(cmd: str) -> str:
    m = policy.RISKY.search(cmd)
    if not m:
        return ""
    t = m.group(0).lower().lstrip()
    if re.match(r"git\b|gh\b", t):
        return "it publishes the project online or changes where it is published"
    if re.match(r"(curl|wget|iwr|invoke-webrequest|irm|invoke-restmethod)\b", t):
        return "it downloads a script from the internet and runs it straight away"
    if re.match(r"(rm|remove-item|del|rmdir|rd)\b", t) or re.search(r"remove-item\b.*-recurse\b", t):
        return "it deletes a whole folder or many files at once, possibly outside the project, with no way back"
    return "it changes the whole PC, not just the project"


def explain_command(command: str, project_dir: str, roots: list[str] | None = None) -> dict:
    roots = roots or [str(project_dir)]
    split = shellcheck.split(str(command))
    cmd = split.visible
    hidden = len(cmd) <= LONG and OBFUSCATED.search(cmd)   # a long command is refused anyway: no slow scan of it
    if hidden or len(cmd) > LONG:
        why = "it is hidden or encoded" if hidden else "it is too long to check part by part"
        return {"sentence": "Runs a command the app could not understand, so read the full text carefully.",
                "risk": HIGH, "reason": f"The app cannot explain it: {why}."}
    parts = [_part(s, roots) for s in _segments(cmd)] or [("does nothing", LOW, "it is empty", False)]
    # the reason of the riskiest part; at equal risk a part that changes something wins over one that only looks
    top = max(range(len(parts)), key=lambda k: (_ORDER[parts[k][1]], parts[k][3]))
    risk, reason = parts[top][1], parts[top][2]
    writes = any(p[3] for p in parts) or bool(shellcheck.MUTATING.search(cmd))
    outside = policy._abs_paths_outside(cmd, roots) + _special_places(cmd)
    notes = ""
    risky = _risky_reason(cmd) or ("the script it runs installs software or changes Windows"
                                   if any(policy.is_risky(b) for b in split.code_bodies) else "")
    v = shellcheck.judge(str(command), roots, plan_approved=True, is_risky=policy.is_risky,
                         outside_paths=policy._abs_paths_outside)
    if risky:
        writes, risk, reason = True, HIGH, risky
        notes = f" This reaches outside the project ({outside[0]})." if outside else ""
    elif v.ask and v.reason != "risky for your PC":   # also sees scripts fed to an interpreter (python - <<EOF)
        writes = True
        risk, reason = HIGH, f"it {v.reason} ({v.what})" if v.what else f"it {v.reason}"
        notes = " This reaches outside the project." if "outside" in v.reason else ""
    elif outside:
        place = outside[0]
        if writes:
            risk, reason = HIGH, f"it changes something outside the project ({place})"
            notes = f" This reaches outside the project ({place})."
        else:
            risk = risk if _ORDER[risk] >= 1 else MEDIUM
            reason = f"it looks at a place outside the project ({place})"
            notes = f" This looks outside the project ({place})."
    elif writes and risk == LOW and shellcheck.MUTATING.search(cmd) and not any(p[3] for p in parts):
        risk, reason = MEDIUM, "part of it changes files"
    if risk != HIGH and any("could not understand" in p[0] for p in parts):
        reason = "the app could not recognise part of this command: read it carefully"
    sentence = parts[0][0][:1].upper() + parts[0][0][1:]
    for p, nxt in zip(parts, parts[1:]):
        sentence += (", " if nxt[0].startswith(("keeps only", "filters")) else ", then ") + nxt[0]
    sentence += "."
    if not writes and not outside and risk == LOW:
        sentence += " It is read-only: nothing is changed."
    sentence += notes
    return {"sentence": sentence, "risk": risk, "reason": reason[:1].upper() + reason[1:] + "."}
