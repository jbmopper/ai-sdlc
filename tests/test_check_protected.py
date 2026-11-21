import json
import subprocess
import sys
from pathlib import Path

import pytest

SDLC = Path(__file__).resolve().parent.parent / "bin" / "sdlc"


def git(repo, *args, stdin=None):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True, input=stdin).stdout


def sdlc(repo, *args, stdin=""):
    return subprocess.run([sys.executable, str(SDLC), "check-protected", *args],
                          cwd=repo, capture_output=True, text=True, input=stdin)


@pytest.fixture
def repo(tmp_path):
    r = tmp_path / "proj"
    r.mkdir()
    git(r, "init", "-q", "-b", "main")
    git(r, "config", "user.email", "t@example.com")
    git(r, "config", "user.name", "t")
    for name in ("AGENTS.md", "DECISIONS.md", "DOCUMENTS.md", "CLAUDE.md", "README.md"):
        (r / name).write_text(f"# {name}\n")
    (r / "contracts").mkdir()
    (r / "contracts" / "2026-10-14-x.md").write_text("# x\n")
    (r / "src").mkdir()
    (r / "src" / "a.py").write_text("x = 1\n")
    git(r, "add", "-A")
    git(r, "commit", "-q", "-m", "init")
    return r


def stage(repo, relpath, text="changed\n"):
    (repo / relpath).write_text(text)
    git(repo, "add", relpath)


# --- pre-commit mode: staged paths -------------------------------------------

def test_on_main_anything_is_allowed(repo):
    stage(repo, "DECISIONS.md")
    r = sdlc(repo)
    assert r.returncode == 0, r.stderr


def test_work_branch_refuses_staged_decisions(repo):
    git(repo, "checkout", "-q", "-b", "unit/2026-10-14-x")
    stage(repo, "DECISIONS.md")
    r = sdlc(repo)
    assert r.returncode == 2
    assert "DECISIONS.md is protected on branch unit/2026-10-14-x" in r.stderr
    assert "needs-decision" in r.stderr


def test_work_branch_refuses_contracts_and_sdlc_dir(repo):
    git(repo, "checkout", "-q", "-b", "unit/x")
    stage(repo, "contracts/2026-10-14-x.md")
    (repo / ".sdlc").mkdir()
    stage(repo, ".sdlc/verdict.md")
    r = sdlc(repo)
    assert r.returncode == 2
    assert "contracts/2026-10-14-x.md is protected" in r.stderr
    assert ".sdlc/verdict.md is protected" in r.stderr


def test_work_branch_allows_ordinary_files(repo):
    git(repo, "checkout", "-q", "-b", "unit/x")
    stage(repo, "src/a.py")
    stage(repo, "README.md")
    r = sdlc(repo)
    assert r.returncode == 0, r.stderr


def test_nested_file_named_like_protected_is_not_protected(repo):
    git(repo, "checkout", "-q", "-b", "unit/x")
    (repo / "src" / "AGENTS.md").write_text("sub\n")
    git(repo, "add", "src/AGENTS.md")
    assert sdlc(repo).returncode == 0


def test_staged_deletion_of_protected_file_is_refused(repo):
    git(repo, "checkout", "-q", "-b", "unit/x")
    git(repo, "rm", "-q", "DOCUMENTS.md")
    r = sdlc(repo)
    assert r.returncode == 2
    assert "DOCUMENTS.md" in r.stderr


def test_detached_head_counts_as_work_branch(repo):
    git(repo, "checkout", "-q", "--detach")
    stage(repo, "AGENTS.md")
    r = sdlc(repo)
    assert r.returncode == 2
    assert "detached HEAD" in r.stderr


def test_explicit_paths_override_staged_set(repo):
    git(repo, "checkout", "-q", "-b", "unit/x")
    assert sdlc(repo, "src/a.py").returncode == 0
    assert sdlc(repo, "DECISIONS.md").returncode == 2


def test_outside_a_git_repo_refuses(tmp_path):
    r = sdlc(tmp_path, "x.md")
    assert r.returncode == 2
    assert "cannot run the gate" in r.stderr


# --- pre-push mode ------------------------------------------------------------

def push_line(remote_ref, local_ref="refs/heads/unit/x"):
    return f"{local_ref} {'a' * 40} {remote_ref} {'b' * 40}\n"


def test_push_to_main_from_unit_branch_is_refused(repo):
    git(repo, "checkout", "-q", "-b", "unit/x")
    r = sdlc(repo, "--push", stdin=push_line("refs/heads/main"))
    assert r.returncode == 2
    assert "Refusing to push refs/heads/main from branch unit/x" in r.stderr


def test_push_of_unit_branch_is_allowed(repo):
    git(repo, "checkout", "-q", "-b", "unit/x")
    r = sdlc(repo, "--push", stdin=push_line("refs/heads/unit/x"))
    assert r.returncode == 0, r.stderr


def test_push_to_main_from_main_is_allowed(repo):
    r = sdlc(repo, "--push", stdin=push_line("refs/heads/main", "refs/heads/main"))
    assert r.returncode == 0, r.stderr


def test_push_branch_deletion_lines_are_ignored(repo):
    git(repo, "checkout", "-q", "-b", "unit/x")
    r = sdlc(repo, "--push", stdin="(delete) 0000 refs/heads/unit/y 0000\n")
    assert r.returncode == 0


# --- Claude Code PreToolUse mode ---------------------------------------------

def hook_json(repo, tool, **tool_input):
    return json.dumps({"tool_name": tool, "tool_input": tool_input, "cwd": str(repo)})


def test_hook_refuses_edit_to_protected_file(repo):
    git(repo, "checkout", "-q", "-b", "unit/x")
    r = sdlc(repo, "--from-hook", stdin=hook_json(repo, "Edit", file_path=str(repo / "DECISIONS.md")))
    assert r.returncode == 2
    assert "DECISIONS.md is protected" in r.stderr


def test_hook_allows_edit_to_ordinary_file(repo):
    git(repo, "checkout", "-q", "-b", "unit/x")
    r = sdlc(repo, "--from-hook", stdin=hook_json(repo, "Write", file_path=str(repo / "src" / "a.py")))
    assert r.returncode == 0, r.stderr


def test_hook_allows_protected_edit_on_main(repo):
    r = sdlc(repo, "--from-hook", stdin=hook_json(repo, "Edit", file_path=str(repo / "DECISIONS.md")))
    assert r.returncode == 0, r.stderr


def test_hook_allows_file_outside_repo(repo, tmp_path):
    git(repo, "checkout", "-q", "-b", "unit/x")
    outside = tmp_path / "elsewhere" / "DECISIONS.md"
    r = sdlc(repo, "--from-hook", stdin=hook_json(repo, "Edit", file_path=str(outside)))
    assert r.returncode == 0, r.stderr


def test_hook_allows_scratch_file_when_cwd_is_outside_any_repo(repo, tmp_path):
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    r = sdlc(scratch, "--from-hook", stdin=hook_json(repo, "Write", file_path=str(scratch / "report.md")))
    assert r.returncode == 0, r.stderr


def test_hook_allows_new_file_in_new_subdir_outside_repo(repo, tmp_path):
    r = sdlc(tmp_path, "--from-hook", stdin=hook_json(repo, "Write", file_path=str(tmp_path / "a" / "b" / "DECISIONS.md")))
    assert r.returncode == 0, r.stderr


def test_hook_finds_repo_from_the_file_not_the_cwd(repo, tmp_path):
    git(repo, "checkout", "-q", "-b", "unit/x")
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    r = sdlc(elsewhere, "--from-hook", stdin=hook_json(repo, "Edit", file_path=str(repo / "DECISIONS.md")))
    assert r.returncode == 2 and "DECISIONS.md is protected on branch unit/x" in r.stderr


def test_hook_checks_multiedit_paths(repo):
    git(repo, "checkout", "-q", "-b", "unit/x")
    payload = json.dumps({"tool_name": "MultiEdit", "tool_input": {
        "edits": [{"file_path": str(repo / "src" / "a.py")}, {"file_path": str(repo / "contracts" / "2026-10-14-x.md")}]}})
    r = sdlc(repo, "--from-hook", stdin=payload)
    assert r.returncode == 2
    assert "contracts/2026-10-14-x.md" in r.stderr


def test_hook_with_malformed_json_refuses(repo):
    git(repo, "checkout", "-q", "-b", "unit/x")
    r = sdlc(repo, "--from-hook", stdin="{not json")
    assert r.returncode == 2
    assert "cannot run the gate" in r.stderr


def test_hook_with_no_path_proceeds(repo):
    git(repo, "checkout", "-q", "-b", "unit/x")
    r = sdlc(repo, "--from-hook", stdin=hook_json(repo, "Edit"))
    assert r.returncode == 0


# --- document status: validated docs are protected (D26) ---------------------

DECISIONS = (
    "# Decisions\n\n| # | Date | Decision |\n|---|---|---|\n"
    "| ~~D1~~ | ~~2026-01-01~~ | ~~The spec is validated.~~ Superseded by D2. |\n"
    "| D2 | 2026-01-02 | Reopen the spec. |\n"
    "| D3 | 2026-01-03 | The spec is validated again. |\n")


def documents(*rows):
    head = "# Documents\n\n| Doc | Purpose | Status |\n|---|---|---|\n"
    return head + "".join(f"| [{p}]({p}) | A doc | {s} |\n" for p, s in rows)


def commit(repo, msg="c"):
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", msg)


@pytest.fixture
def spec_repo(repo):
    (repo / "SPEC.md").write_text("# spec\n")
    (repo / "design.md").write_text("# design\n")
    (repo / "DECISIONS.md").write_text(DECISIONS)
    (repo / "DOCUMENTS.md").write_text(documents(("SPEC.md", "validated D3"), ("design.md", "derived D3")))
    commit(repo, "validate the spec")
    return repo


def test_unit_cannot_change_a_validated_doc_but_can_change_a_derived_one(spec_repo):
    git(spec_repo, "checkout", "-q", "-b", "unit/x")
    stage(spec_repo, "design.md")
    assert sdlc(spec_repo).returncode == 0
    stage(spec_repo, "SPEC.md")
    r = sdlc(spec_repo)
    assert r.returncode == 2
    assert "SPEC.md is validated (D3); a unit cannot change the specification it is held to" in r.stderr
    assert "design.md" not in r.stderr


def test_unit_cannot_change_a_doc_under_revision(spec_repo):
    (spec_repo / "DOCUMENTS.md").write_text(documents(("SPEC.md", "under revision D2")))
    commit(spec_repo)
    git(spec_repo, "checkout", "-q", "-b", "unit/x")
    stage(spec_repo, "SPEC.md")
    r = sdlc(spec_repo)
    assert r.returncode == 2 and "SPEC.md is under revision (D2)" in r.stderr


def test_main_refuses_a_change_to_a_validated_doc_and_names_the_way_through(spec_repo):
    stage(spec_repo, "SPEC.md")
    r = sdlc(spec_repo)
    assert r.returncode == 2
    assert "SPEC.md is validated (D3)" in r.stderr and "`under revision Dn`" in r.stderr


def test_main_allows_the_change_once_the_row_is_under_revision(spec_repo):
    stage(spec_repo, "SPEC.md")
    stage(spec_repo, "DOCUMENTS.md", documents(("SPEC.md", "under revision D2")))
    assert sdlc(spec_repo).returncode == 0
    commit(spec_repo, "reopen")
    stage(spec_repo, "SPEC.md", "revised\n")
    assert sdlc(spec_repo).returncode == 0


def test_the_staged_row_counts_not_the_working_tree(spec_repo):
    stage(spec_repo, "SPEC.md")
    (spec_repo / "DOCUMENTS.md").write_text(documents(("SPEC.md", "under revision D2")))  # not staged
    assert sdlc(spec_repo).returncode == 2


def test_under_revision_must_cite_a_live_decision(spec_repo):
    for d in ("D1", "D9"):  # superseded, and absent
        stage(spec_repo, "SPEC.md")
        stage(spec_repo, "DOCUMENTS.md", documents(("SPEC.md", f"under revision {d}")))
        r = sdlc(spec_repo)
        assert r.returncode == 2 and f"marked under revision by {d}, which is not a live decision" in r.stderr


def test_clearing_the_status_does_not_unlock_a_validated_doc(spec_repo):
    stage(spec_repo, "SPEC.md")
    stage(spec_repo, "DOCUMENTS.md", documents(("SPEC.md", "")))
    r = sdlc(spec_repo)
    assert r.returncode == 2 and "SPEC.md is validated (D3)" in r.stderr


def test_the_validating_commit_may_change_the_doc_and_then_it_is_locked(spec_repo):
    (spec_repo / "DOCUMENTS.md").write_text(documents(("SPEC.md", "under revision D2")))
    commit(spec_repo, "reopen")
    stage(spec_repo, "SPEC.md", "final\n")
    stage(spec_repo, "DOCUMENTS.md", documents(("SPEC.md", "validated D3")))
    assert sdlc(spec_repo).returncode == 0
    commit(spec_repo, "validate")
    stage(spec_repo, "SPEC.md", "drift\n")
    assert sdlc(spec_repo).returncode == 2


def test_a_first_validation_may_change_the_doc(repo):
    (repo / "SPEC.md").write_text("# spec\n")
    (repo / "DECISIONS.md").write_text(DECISIONS)
    (repo / "DOCUMENTS.md").write_text(documents(("SPEC.md", "")))
    commit(repo)
    stage(repo, "SPEC.md", "final\n")
    stage(repo, "DOCUMENTS.md", documents(("SPEC.md", "validated D3")))
    assert sdlc(repo).returncode == 0


def test_a_listed_directory_covers_the_files_under_it(spec_repo):
    (spec_repo / "spec").mkdir()
    (spec_repo / "spec" / "a.md").write_text("a\n")
    (spec_repo / "DOCUMENTS.md").write_text(documents(("spec/", "validated D3")))
    commit(spec_repo)
    stage(spec_repo, "spec/a.md")
    r = sdlc(spec_repo)
    assert r.returncode == 2 and "spec/a.md is validated (D3)" in r.stderr


def test_an_unreadable_status_refuses_until_documents_md_is_fixed(spec_repo):
    stage(spec_repo, "DOCUMENTS.md", documents(("SPEC.md", "validted D3")))
    stage(spec_repo, "src/a.py")
    r = sdlc(spec_repo)
    assert r.returncode == 2
    assert "'validted D3' for SPEC.md is not one the tools read" in r.stderr
    fix = hook_json(spec_repo, "Edit", file_path=str(spec_repo / "DOCUMENTS.md"))
    assert sdlc(spec_repo, "--from-hook", stdin=fix).returncode == 0


def test_a_table_without_a_status_column_carries_no_status(repo):
    (repo / "SPEC.md").write_text("# spec\n")
    (repo / "DOCUMENTS.md").write_text("# Documents\n\n| Doc | Purpose |\n|---|---|\n| [SPEC.md](SPEC.md) | validated D3 |\n")
    commit(repo)
    stage(repo, "SPEC.md")
    assert sdlc(repo).returncode == 0


def test_hook_refuses_an_edit_to_a_validated_doc_on_main_until_the_row_changes(spec_repo):
    edit = hook_json(spec_repo, "Edit", file_path=str(spec_repo / "SPEC.md"))
    r = sdlc(spec_repo, "--from-hook", stdin=edit)
    assert r.returncode == 2 and "SPEC.md is validated (D3)" in r.stderr
    (spec_repo / "DOCUMENTS.md").write_text(documents(("SPEC.md", "under revision D2")))
    assert sdlc(spec_repo, "--from-hook", stdin=edit).returncode == 0


def test_hook_refuses_an_edit_to_a_validated_doc_in_a_unit(spec_repo):
    git(spec_repo, "checkout", "-q", "-b", "unit/x")
    r = sdlc(spec_repo, "--from-hook", stdin=hook_json(spec_repo, "Write", file_path=str(spec_repo / "SPEC.md")))
    assert r.returncode == 2 and "a unit cannot change the specification" in r.stderr
