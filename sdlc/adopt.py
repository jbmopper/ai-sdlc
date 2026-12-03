"""`sdlc adopt <repo>`: install the substrate and hooks into a project (D7).

Dry-run by default: prints one line per item saying what would happen.
`--apply` performs it. Existing files are kept unless `--force`, which still
never touches DOCUMENTS.md or DECISIONS.md: those are Jules's records. Existing git
hooks are chained after ours, never replaced: the old hook moves to
`<hook>.sdlc-chained` and our wrapper runs it after the gate passes. A second
run is a no-op.

The Claude Code hook goes in `.claude/settings.local.json`, which is per
machine and gitignored, like the git hooks: the path to `bin/sdlc` is this
machine's, and a clone elsewhere gets no gate until adopt or sync runs there.
A hook an earlier adopt wrote into the committed `.claude/settings.json` is
removed, and the file with it if nothing else is left.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from . import git

REFUSE = 2
HERE = Path(__file__).resolve().parent.parent
SDLC_BIN = HERE / "bin" / "sdlc"
TEMPLATES = HERE / "templates"
SUBSTRATE = ("CLAUDE.md", "AGENTS.md", "DOCUMENTS.md", "DECISIONS.md")
RECORDS_NEVER_OVERWRITTEN = ("DOCUMENTS.md", "DECISIONS.md")  # Jules's records; --force does not touch them
GIT_HOOKS = ("pre-commit", "pre-push")
MARKER = "# ai-sdlc hook"
CHAINED_SUFFIX = ".sdlc-chained"
MARKED = "AGENTS.md"  # carries the sync marker
SHARED_SETTINGS = ".claude/settings.json"
LOCAL_SETTINGS = ".claude/settings.local.json"
IGNORED = ((".sdlc/", (".sdlc", ".sdlc/")), (LOCAL_SETTINGS, (LOCAL_SETTINGS, "/" + LOCAL_SETTINGS)))


class AdoptError(RuntimeError):
    pass


def sdlc_ref(shell: bool) -> str:
    """bin/sdlc as written into a project. Under the home directory it is
    home-relative, so a project adopted on one machine works on another with a
    different user name and the tools at the same place under home: `$HOME/...`
    for hooks, which run in a shell, `~/...` for AGENTS.md. Elsewhere, absolute."""
    try:
        rel = SDLC_BIN.relative_to(Path.home().resolve())
    except ValueError:
        return str(SDLC_BIN)
    return f"{'$HOME' if shell else '~'}/{rel}"


def render_template(name: str, project: str, description: str | None) -> str:
    text = render_text((TEMPLATES / name).read_text(), project, description, sdlc_ref(shell=False))
    if name == MARKED:
        text = with_marker(text, source_head())
    return text


def source_head(source: Path = HERE) -> str:
    """The ai-sdlc commit the templates come from, recorded in AGENTS.md so
    `sdlc sync` knows what a project was last brought up to date with."""
    return git.run(["rev-parse", "HEAD"], source).strip()


def with_marker(text: str, sha: str) -> str:
    return text.rstrip("\n") + f"\n\n<!-- ai-sdlc: {sha} -->\n"


def render_text(text: str, project: str, description: str | None, sdlc_path: str) -> str:
    text = text.replace("{{project}}", project).replace("@SDLC@", sdlc_path)
    if description:
        text = text.replace("{{one-line description}}", description)
    else:
        text = text.replace("**{{project}}** — {{one-line description}}.", f"**{project}**.")
        text = text.replace(f"**{project}** — {{{{one-line description}}}}.", f"**{project}**.")
    return text


def render_hook(name: str, chained: Path | None) -> str:
    text = (HERE / "hooks" / "git" / name).read_text()
    return text.replace("@SDLC@", sdlc_ref(shell=True)).replace("@CHAINED@", str(chained) if chained else "")


def hook_entry() -> dict:
    text = (HERE / "hooks" / "claude" / "settings.json").read_text().replace("@SDLC@", sdlc_ref(shell=True))
    return json.loads(text)["hooks"]["PreToolUse"][0]


def our_hook(settings: dict) -> dict | None:
    for entry in settings.get("hooks", {}).get("PreToolUse", []):
        for h in entry.get("hooks", []):
            if "check-protected --from-hook" in h.get("command", ""):
                return h
    return None


def without_our_hook(settings: dict) -> bool:
    """Remove our hook from settings in place, pruning what it leaves empty.
    Returns whether it was there."""
    hooks = settings.get("hooks", {})
    entries = hooks.get("PreToolUse", [])
    kept, found = [], False
    for entry in entries:
        rest = [h for h in entry.get("hooks", []) if "check-protected --from-hook" not in h.get("command", "")]
        found |= len(rest) != len(entry.get("hooks", []))
        if rest or not entry.get("hooks"):
            kept.append({**entry, "hooks": rest} if "hooks" in entry else entry)
    if not found:
        return False
    if kept:
        hooks["PreToolUse"] = kept
    else:
        hooks.pop("PreToolUse", None)
    if not hooks:
        settings.pop("hooks", None)
    return True


def plan(repo: Path, force: bool, description: str | None) -> list[tuple[str, str, object]]:
    """Return (action, target, payload) tuples. Actions: create, keep, overwrite, chain, merge, noop."""
    root = git.toplevel(repo)
    project = root.name
    items: list[tuple[str, str, object]] = []

    for name in SUBSTRATE:
        target = root / name
        content = render_template(name, project, description)
        if not target.exists():
            items.append(("create", str(target), content))
        elif target.read_text() == content:
            items.append(("noop", str(target), None))
        elif force and name not in RECORDS_NEVER_OVERWRITTEN:
            items.append(("overwrite", str(target), content))
        else:
            items.append(("keep", str(target), None))

    hooks_dir = Path(git.run(["rev-parse", "--git-path", "hooks"], root).strip())
    if not hooks_dir.is_absolute():
        hooks_dir = root / hooks_dir
    for name in GIT_HOOKS:
        target = hooks_dir / name
        chained_path = hooks_dir / (name + CHAINED_SUFFIX)
        if target.exists() and MARKER in target.read_text():
            desired = render_hook(name, chained_path if chained_path.exists() else None)
            items.append(("noop" if target.read_text() == desired else "overwrite", str(target), desired))
        elif target.exists():
            items.append(("chain", str(target), render_hook(name, chained_path)))
        else:
            items.append(("create", str(target), render_hook(name, None)))

    if git.run(["ls-files", "--", LOCAL_SETTINGS], root).strip():
        raise AdoptError(f"{LOCAL_SETTINGS} is tracked, so the hook adopt writes there would be committed with "
                         f"this machine's path. Untrack it (git rm --cached {LOCAL_SETTINGS}), commit, and adopt again.")

    gitignore = root / ".gitignore"
    existing = gitignore.read_text() if gitignore.exists() else ""
    present = {line.strip() for line in existing.splitlines()}
    missing = [line for line, spellings in IGNORED if not present & set(spellings)]
    if not missing:
        items.append(("noop", str(gitignore), None))
    else:
        sep = "" if not existing or existing.endswith("\n") else "\n"
        items.append(("append", str(gitignore), existing + sep + "".join(m + "\n" for m in missing)))

    shared_path = root / SHARED_SETTINGS
    if shared_path.exists():
        shared = json.loads(shared_path.read_text())
        if without_our_hook(shared):
            if shared:
                items.append(("strip", str(shared_path), json.dumps(shared, indent=2) + "\n"))
            else:
                items.append(("delete", str(shared_path), None))

    settings_path = root / LOCAL_SETTINGS
    settings = json.loads(settings_path.read_text()) if settings_path.exists() else {}
    entry = hook_entry()
    ours = our_hook(settings)
    if ours is None:
        settings.setdefault("hooks", {}).setdefault("PreToolUse", []).append(entry)
        items.append(("merge", str(settings_path), json.dumps(settings, indent=2) + "\n"))
    elif ours["command"] == entry["hooks"][0]["command"]:
        items.append(("noop", str(settings_path), None))
    else:  # an earlier adopt wrote another path to bin/sdlc
        ours["command"] = entry["hooks"][0]["command"]
        items.append(("update", str(settings_path), json.dumps(settings, indent=2) + "\n"))
    return items


def execute(items: list[tuple[str, str, object]]) -> None:
    for action, target, payload in items:
        t = Path(target)
        if action == "delete":
            t.unlink()
        if action == "chain":
            t.rename(t.with_name(t.name + CHAINED_SUFFIX))
        if action in ("create", "overwrite", "merge", "update", "chain", "append", "strip"):
            t.parent.mkdir(parents=True, exist_ok=True)
            t.write_text(payload)  # type: ignore[arg-type]
            if isinstance(payload, str) and payload.startswith("#!"):
                t.chmod(0o755)


VERBS = {
    "create": ("would create", "created"),
    "overwrite": ("would overwrite", "overwrote"),
    "keep": ("would keep (exists, differs; use --force to overwrite)", "kept (exists, differs; use --force to overwrite)"),
    "chain": (f"would chain existing hook as *{CHAINED_SUFFIX} after the gate", f"chained existing hook as *{CHAINED_SUFFIX} after the gate"),
    "merge": ("would add the PreToolUse hook to", "added the PreToolUse hook to"),
    "strip": ("would remove the PreToolUse hook (now per machine) from", "removed the PreToolUse hook (now per machine) from"),
    "delete": ("would delete (it held only the PreToolUse hook, now per machine)", "deleted (it held only the PreToolUse hook, now per machine)"),
    "update": ("would update the sdlc path in the PreToolUse hook in", "updated the sdlc path in the PreToolUse hook in"),
    "append": ("would add missing ignore lines to", "added missing ignore lines to"),
    "noop": ("already in place", "already in place"),
}


def main(repo: str, apply: bool, force: bool, description: str | None = None) -> int:
    try:
        items = plan(Path(repo), force, description)
    except (AdoptError, git.GitError, OSError, json.JSONDecodeError) as e:
        print(f"sdlc adopt: cannot plan ({e}); refusing.", file=sys.stderr)
        return REFUSE
    if apply:
        execute(items)
    print(f"sdlc adopt {repo}: {'applied' if apply else 'dry run (pass --apply to perform)'}")
    for action, target, _ in items:
        print(f"  {VERBS[action][1 if apply else 0]}: {target}")
    return 0
