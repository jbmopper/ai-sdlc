"""`sdlc contract check`: the definition of ready for a work unit (D8, D18).

A contract passes when:

- it lives at `<project>/contracts/YYYY-MM-DD-slug.md`;
- every section 5 heading is present with real content, not the template's
  guidance line or a `{{placeholder}}`;
- Authoritative inputs cite at least one document listed in DOCUMENTS.md or
  one decision in DECISIONS.md, and every citation resolves (listed doc,
  existing and unsuperseded D-number);
- no cited doc is under revision, or validated or derived by a superseded
  decision (D25);
- a `Reserved:` line names the choices that return to Jules (or "none");
- Effort and stopping carries `Turns:` and `Repairs:` as positive integers (D17);
- Acceptance and closure carries a `Tests:` command, which review runs in the
  worktree and integrate runs on the merged result.

A cited `.md` file must be listed. A cited file of any other type counts as an
authoritative input, and goes to the reviewer, when it is listed or sits
under a listed directory; otherwise it is a reference to code and is left
alone, unless it is a link to a path that does not exist.

The check prints what is missing and what would resolve it, and exits 2.
On success it prints the parsed unit summary that `dispatch` consumes.
"""
from __future__ import annotations

import json
import re
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

from . import git, substrate
from .substrate import DERIVED, UNDER_REVISION, VALIDATED

REFUSE = 2
HEADINGS = (
    "Purpose and relationship",
    "Scope and return",
    "Authoritative inputs",
    "Execution arrangement",
    "Effort and stopping",
    "Acceptance and closure",
)
FILENAME = re.compile(r"^(\d{4}-\d{2}-\d{2})-([a-z0-9][a-z0-9-]*)\.md$")
TEMPLATE = Path(__file__).resolve().parent.parent / "templates" / "CONTRACT.md"


@dataclass
class Contract:
    path: str
    unit: str
    branch: str
    turns: int
    repairs: int
    reserved: str
    tests: str
    model: str | None
    docs: list[str] = field(default_factory=list)
    decisions: list[str] = field(default_factory=list)


def split_sections(text: str) -> dict[str, str]:
    sections: dict[str, str] = {}
    current = None
    for line in text.splitlines():
        m = re.match(r"^## (.+?)\s*$", line)
        if m:
            current = m.group(1)
            sections[current] = ""
        elif current is not None:
            sections[current] += line + "\n"
    return sections


def guidance_lines() -> set[str]:
    """The template's one-line descriptions, which count as placeholders."""
    if not TEMPLATE.exists():
        return set()
    return {ln.strip() for ln in split_sections(TEMPLATE.read_text()).values()
            for ln in ln.splitlines() if ln.strip() and ":" not in ln.split()[0]}


def keyvalue(body: str, key: str) -> str | None:
    m = re.search(rf"^{key}:\s*(.+?)\s*$", body, flags=re.MULTILINE | re.IGNORECASE)
    return m.group(1) if m else None


def citations(body: str, docs: substrate.Documents, root: Path) -> tuple[list[str], list[str], list[str]]:
    """(cited documents, cited decisions, problems) in an Authoritative inputs section."""
    links = [substrate.clean(m.group(1)) for m in re.finditer(r"\]\(([^)#\s]+)\)", body)]
    ticks = [substrate.clean(t) for t in re.findall(r"`([^`\s]+)`", body)]
    cited, problems = [], []
    for path, is_link in [(p, True) for p in links] + [(p, False) for p in ticks]:
        if "://" in path or path.startswith("mailto:") or path.endswith("/"):
            continue
        if path.endswith(".md") or docs.is_listed(path):
            cited.append(path)
        elif is_link and not (root / path).exists():
            problems.append(f"Cited path {path} does not exist.")
    return sorted(set(cited)), sorted(set(re.findall(r"\bD\d+\b", body))), problems


def status_problem(doc: str, status: substrate.Status | None, live: set[str], dead: set[str]) -> str | None:
    """Why a doc with this status cannot be cited, or None when it can."""
    if status is None:
        return None
    if status.kind == UNDER_REVISION:
        return (f"Cited document {doc} is under revision ({status.decision}). No contract is written against it "
                f"until a decision validates it again.")
    if status.decision in dead and status.kind == VALIDATED:
        return (f"Cited document {doc} is marked validated by {status.decision}, which is superseded. Its row in "
                f"DOCUMENTS.md is out of date: mark it under revision, or name the decision that validated it again.")
    if status.decision in dead and status.kind == DERIVED:
        return (f"Cited document {doc} was derived from the specification {status.decision} validated, and "
                f"{status.decision} is superseded. Derive or review it against the current specification before citing it.")
    if status.decision not in live:
        return f"Cited document {doc} is marked {status.kind} by {status.decision}, which is not in DECISIONS.md."
    return None


def check(path: Path) -> tuple[Contract | None, list[str]]:
    problems: list[str] = []
    path = path.resolve()
    if not path.exists():
        return None, [f"{path} does not exist."]
    root = git.toplevel(path.parent)

    m = FILENAME.match(path.name)
    if path.parent != root / "contracts" or not m:
        problems.append(
            f"Contract must live at {root / 'contracts'}/YYYY-MM-DD-slug.md so dispatch can find it; got {path}.")
        unit = path.stem
    else:
        unit = path.stem

    text = path.read_text()
    if "{{" in text:
        problems.append("Template placeholders ({{...}}) remain; fill every one.")

    sections = split_sections(text)
    guidance = guidance_lines()
    for h in HEADINGS:
        if h not in sections:
            problems.append(f"Missing section '## {h}'.")
            continue
        content = [ln.strip() for ln in sections[h].splitlines()
                   if ln.strip() and ln.strip() not in guidance and not re.match(r"^\w+:\s", ln.strip())]
        if not content:
            problems.append(f"Section '## {h}' has no content beyond the template's guidance.")

    reserved = keyvalue(text, "Reserved")
    if reserved is None:
        problems.append("No `Reserved:` line. Name the choices that return to Jules, or write `Reserved: none`.")

    effort = sections.get("Effort and stopping", "")
    turns = keyvalue(effort, "Turns")
    repairs = keyvalue(effort, "Repairs")
    for name, val in (("Turns", turns), ("Repairs", repairs)):
        if val is None:
            problems.append(f"No `{name}:` line under Effort and stopping (D17).")
        elif not val.isdigit() or int(val) <= 0:
            problems.append(f"`{name}:` must be a positive integer; got {val!r}.")

    tests = keyvalue(sections.get("Acceptance and closure", ""), "Tests")
    if tests is None:
        problems.append("No `Tests:` line under Acceptance and closure. Name the command that establishes the change.")

    try:
        index = substrate.documents(root)
    except substrate.SubstrateError as e:
        return None, problems + [str(e)]
    docs, decisions, broken = citations(sections.get("Authoritative inputs", ""), index, root)
    problems += broken
    if not docs and not decisions:
        problems.append("Authoritative inputs cite nothing. Cite at least one document listed in DOCUMENTS.md or one D-number.")
    live, dead = substrate.decisions(root)
    for d in docs:
        if not index.is_listed(d):
            problems.append(f"Cited document {d} is not listed in DOCUMENTS.md, so it is not canonical.")
        elif (why := status_problem(d, index.status_of(d), live, dead)):
            problems.append(why)
    for d in decisions:
        if d in dead:
            problems.append(f"{d} is superseded in DECISIONS.md; cite the decision that replaced it.")
        elif d not in live:
            problems.append(f"{d} is not in DECISIONS.md.")

    if problems:
        return None, problems
    return Contract(
        path=str(path), unit=unit, branch=f"unit/{unit}",
        turns=int(turns), repairs=int(repairs), reserved=reserved, tests=tests,
        model=keyvalue(text, "Model"), docs=docs, decisions=decisions,
    ), []


def main(file: str, as_json: bool = False) -> int:
    try:
        contract, problems = check(Path(file))
    except (git.GitError, OSError) as e:
        print(f"sdlc contract check: cannot run the gate ({e}); refusing.", file=sys.stderr)
        return REFUSE
    if problems:
        print(f"sdlc contract check: {file} is not ready.", file=sys.stderr)
        for p in problems:
            print(f"  - {p}", file=sys.stderr)
        return REFUSE
    assert contract is not None
    if as_json:
        print(json.dumps(asdict(contract), indent=2))
    else:
        print(f"ready: {contract.unit} -> {contract.branch}; turns={contract.turns} repairs={contract.repairs}; "
              f"reserved={contract.reserved}; cites {len(contract.docs)} doc(s), {len(contract.decisions)} decision(s)")
    return 0
