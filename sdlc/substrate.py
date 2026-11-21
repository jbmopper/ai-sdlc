"""Readers for a project's DOCUMENTS.md and DECISIONS.md.

DOCUMENTS.md lists the canonical docs. A table whose header has a `Status`
column carries the status the tools act on (D25), one of:

- `validated Dn`: Jules validated the doc by that decision. It is protected.
- `under revision Dn`: architecture reopened it by that decision. It is not a
  basis for new work.
- `derived Dn`: agents wrote it from the specification Dn validated, and it
  passed independent review against it.

An empty Status cell means the tools do nothing special with the doc; its
status is then whatever its row says in plain words (D23). Any other text in
the cell is an error, so a mistyped status cannot leave a doc unprotected.

A row that links a directory covers every file under it.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from . import git

DOCUMENTS = "DOCUMENTS.md"
DECISIONS = "DECISIONS.md"
VALIDATED, UNDER_REVISION, DERIVED = "validated", "under revision", "derived"

LINK = re.compile(r"\]\(([^)#]+)\)")
STATUS = re.compile(rf"^({VALIDATED}|{UNDER_REVISION}|{DERIVED})\s+\(?(D\d+)\)?$", re.IGNORECASE)
SEPARATOR = re.compile(r"^:?-+:?$")


class SubstrateError(ValueError):
    pass


@dataclass(frozen=True)
class Status:
    kind: str
    decision: str

    def __str__(self) -> str:
        return f"{self.kind} ({self.decision})"


@dataclass(frozen=True)
class Documents:
    listed: frozenset[str] = frozenset()
    statuses: tuple[tuple[str, Status], ...] = ()

    def is_listed(self, path: str) -> bool:
        return path in self.listed or any(d.endswith("/") and path.startswith(d) for d in self.listed)

    def status_of(self, path: str) -> Status | None:
        """The status of `path`: its own row's, else the nearest listed directory's."""
        best: tuple[int, Status] | None = None
        for target, status in self.statuses:
            if target == path:
                return status
            if target.endswith("/") and path.startswith(target) and (best is None or len(target) > best[0]):
                best = (len(target), status)
        return best[1] if best else None


def clean(path: str) -> str:
    return path.strip().removeprefix("./")


def parse_documents(text: str, strict: bool = True) -> Documents:
    """Parse DOCUMENTS.md. With `strict`, a Status cell the tools cannot read raises."""
    listed = frozenset(clean(m.group(1)) for m in LINK.finditer(text))
    statuses: list[tuple[str, Status]] = []
    column: int | None = None
    for line in text.splitlines():
        line = line.strip()
        if not line.startswith("|"):
            column = None
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if all(SEPARATOR.match(c) for c in cells):
            continue
        names = [c.strip("*` ").lower() for c in cells]
        if "status" in names and not LINK.search(line):
            column = names.index("status")
            continue
        if column is None or len(cells) <= column:
            continue
        cell = cells[column].strip("*` ")
        if not cell:
            continue
        link = LINK.search(line)
        m = STATUS.match(cell)
        if m and link:
            statuses.append((clean(link.group(1)), Status(m.group(1).lower(), m.group(2).upper())))
        elif strict:
            what = f"for {clean(link.group(1))}" if link else "on a row that links no doc"
            raise SubstrateError(
                f"{DOCUMENTS}: Status {cell!r} {what} is not one the tools read. Use `validated Dn`, "
                f"`under revision Dn`, or `derived Dn`, or leave the cell empty and say it in the row's Purpose.")
    return Documents(listed, tuple(statuses))


def parse_decisions(text: str) -> tuple[set[str], set[str]]:
    """(live, superseded) D-numbers from DECISIONS.md."""
    live, dead = set(), set()
    for line in text.splitlines():
        m = re.match(r"^\|\s*(~~)?(D\d+)(~~)?\s*\|", line)
        if m:
            (dead if m.group(1) else live).add(m.group(2))
    return live, dead


def text_at(root: Path, name: str, at: str | None) -> str:
    """A file's text in the working tree (`at` None), the index (`:`), or a commit. Empty when it is not there."""
    if at is None:
        p = root / name
        return p.read_text() if p.exists() else ""
    return git.show(f"{'' if at == ':' else at}:{name}", root) or ""


def documents(root: Path, at: str | None = None, strict: bool = True) -> Documents:
    return parse_documents(text_at(root, DOCUMENTS, at), strict)


def decisions(root: Path, at: str | None = None) -> tuple[set[str], set[str]]:
    return parse_decisions(text_at(root, DECISIONS, at))
