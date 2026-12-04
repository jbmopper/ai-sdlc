# Decisions

Only decisions Jules has validated. Append-only: a reversed decision is struck through, and notes the decision that supersedes it.

| # | Date | Decision |
|---|---|---|
| D1 | 2026-09-22 | Build the SDLC system first, then use it to finish `resume-lambda`. `resume-lambda` is the motivating failure: a lightweight "just talk to agents" approach drifted requirements despite care. |
| ~~D2~~ | ~~2026-09-22~~ | ~~`resume-lambda` runs the first bounded qualification trial. `aur-detonationpot` never was the trial.~~ Superseded by D19. |
| D3 | 2026-09-22 | Claude first, ultimately provider agnostic. CLAUDE.md points to AGENTS.md. Logic lives in files and scripts any agent can use. |
| D4 | 2026-09-22 | Enforcement lives on the machine. No GitHub branch protection or rulesets. |
| D5 | 2026-09-22 | Integration flow: writer, then independent review, then record nonblocking findings, then the agent merges and deletes the worktree and branch. Not "agent opens PR, Jules merges." |
| D6 | 2026-09-22 | Retired documents are deleted. Git history is the archive. |
| D7 | 2026-10-02 | The `exoplanet` layout (CLAUDE.md, AGENTS.md, DOCUMENTS.md, DECISIONS.md) is the shape for adopted projects. Not necessarily exact. |
| D8 | 2026-10-02 | A work-unit plan document (the section 5 contract) is the launch point for a subagent. It is the definition of ready. |
| D9 | 2026-10-02 | Verdicts are not decisions. A verdict is the reviewer's output for one branch at one commit; a decision is Jules's validated direction. They do not share a file. |
| D10 | 2026-10-02 | Squash merge on integration. |
| D11 | 2026-10-13 | The tools live in `~/Dev/ai-sdlc`, a separate repository from `dev-infra`. |
| D12 | 2026-10-13 | Increment one: the adopt template, the contract convention, the review script with verdict storage, the integrate script, and git and Claude Code hooks that wrap those scripts. No tracker, coordinator recovery, or release stream until the trial shows they earn their cost. |
| D13 | 2026-10-13 | Review verdicts live outside the writer's worktree, in the main checkout. Trial of the agent proposal; revisit if it fails. |
| D14 | 2026-10-13 | Agents run the scripts. A coordinator agent calls `sdlc` subcommands; Jules is not the operator of the pipeline. |
| D15 | 2026-10-13 | The lifecycle design moves from `dev-infra/docs/ai-sdlc.md` into this repository as `docs/ai-sdlc.md`. |
| D16 | 2026-10-14 | Proposed decisions have no file of their own. A proposal from a work unit goes in the verdict's needs-decision list and reaches Jules in the batched summary; he accepts it by appending to DECISIONS.md, or it dies with the branch. A proposal that must outlive a unit is a deferred question and lives in the spec or design doc with its trigger. |
| D17 | 2026-10-14 | Effort units: a per-dispatch turn cap and the repair-round limit are enforced. Tokens and wallclock are recorded in the work record, not enforced. |
| D18 | 2026-10-14 | Contracts live in a `contracts/` directory in the adopted project, one file per unit named by date and slug. The branch, worktree, and verdict share the unit id. The coordinator commits the contract to main before dispatch, so it is protected from the writer. Contracts are not listed in DOCUMENTS.md; the directory is the index. |
| D19 | 2026-10-14 | The first trial runs in a different project than `resume-lambda`, not yet named here. Supersedes D2. |
| D20 | 2026-10-14 | The turn cap in D17 is not enforced by tooling for now. It may be given to the writer as an instruction, or skipped. Repair rounds remain enforced by `sdlc review`. |
| D21 | 2026-10-14 | Contracts carry a `Tests:` line naming the command that establishes the change. `sdlc review` runs it in the worktree; `sdlc integrate` runs it on the merged tree and refuses on failure. |
| D22 | 2026-10-14 | `ai-sdlc` is a public repository at `jbmopper/ai-sdlc`. |
| D23 | 2026-11-10 | Listed docs say their status in plain words. A listed doc is canonical unless its DOCUMENTS.md row marks it as a draft, research, notes, or otherwise not validated; then it is input, never direction. Unvalidated work in a repo says so in its row and at the top of the file. When a spec is validated, research it superseded is deleted or relabeled as its sources. |
| D24 | 2026-11-10 | Going back into architecture is a recorded decision. It supersedes the decision that validated the affected docs, and those docs are marked under revision at the top of the file and in DOCUMENTS.md. Architecture then re-exits as normal, by a decision validating the revised docs. The procedure is in WORKFLOW.md. |
| D25 | 2026-11-20 | DOCUMENTS.md carries a Status cell that the tools read, with three values: `validated Dn`, `under revision Dn`, and `derived Dn`. Everything else about a doc's status stays in plain words in its row (D23). A derived doc is one that agents wrote from the specification Dn validated and that passed independent review against it. It is direction as far as it agrees with that specification, and the specification governs where they differ. `sdlc contract check` refuses a citation of a doc under revision, and of a doc validated or derived by a superseded decision. |
| D26 | 2026-11-20 | A validated doc is protected. A unit cannot change it, nor a doc under revision. On main it cannot change until its Status says `under revision`, citing a live decision (D24). Protection starts when the row says `validated` and needs no other switch. The machine cannot tell Jules from an agent on main, so there the gate checks the procedure, not the actor. |
| D27 | 2026-11-25 | Agents remediate without restating. When Jules has an idea removed, the commit message is "Remediate agent confusion" with no body, and nothing in the repo says what was removed or why. Agents never read the diff of such a commit, or look elsewhere for what it removed. The rule is in AGENTS.md and the template. |
| D28 | 2026-12-02 | A clone of an adopted project on a machine without ai-sdlc gets no errors from ai-sdlc's hooks. So the hooks are installed per machine: the git hooks in the hooks directory, and the Claude Code hook in `.claude/settings.local.json`, which `sdlc adopt` and `sdlc sync` write, gitignore, and remove from a committed `.claude/settings.json`. Until adopt or sync runs on a machine, its clone has no gate on main. |
| D29 | 2026-12-04 | Before Jules validates a specification, an agent that did not write it reviews it with Jules, in a session. It gives the spec a third reader besides Jules and its writers. The review informs Jules's validation and does not replace it. |
