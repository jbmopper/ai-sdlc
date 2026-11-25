# AGENTS.md

Instructions for every agent working on this repository.

**{{project}}** — {{one-line description}}. The operator is Jules.

## Start here

Read [DOCUMENTS.md](DOCUMENTS.md) and [DECISIONS.md](DECISIONS.md) before doing anything else.

## Rules

- **Never assume.** If something is undecided or ambiguous, ask Jules.
- **Only listed docs are canonical, and only as far as their row says.** DOCUMENTS.md lists them. A row that marks a doc as a draft, research, notes, or otherwise not validated makes it input, never direction. Anything unlisted is not canonical.
- **A validated doc changes only through a decision.** Once a doc's Status in DOCUMENTS.md says `validated`, nobody edits it until Jules records a decision reopening it and its Status says `under revision`. A `derived` doc is direction as far as it agrees with the specification it was derived from; the specification governs.
- **Only validated decisions go in DECISIONS.md.** Agents propose entries. Jules validates them.
- **DECISIONS.md is append-only.** A reversed decision is struck through, and notes the decision that supersedes it.
- **Work from a contract.** A work unit starts when its contract passes `@SDLC@ contract check`. The contract is the specification you are held to.
- **The work record is the commit messages.** The reviewer never sees your transcript or any report you write elsewhere. Put assumptions, discoveries, and deviations in commit bodies, and summarize in the final commit.
- **Work in a branch and commit as you go.** Integration is `@SDLC@ integrate` after review, never a manual merge.
- **The tool is `@SDLC@`.** Always call it by that full path; it is not on PATH.
- **Keep wrong turns out.** Abandoned ideas never go anywhere a future session will read. Unvalidated work in the repo says so, in its DOCUMENTS.md row and at the top of the file.
- **Remediate without restating.** When Jules has an idea removed, the commit message is "Remediate agent confusion" with no body, and nothing in the repo says what was removed or why. Never read the diff of a commit with that message, or look anywhere else for what it removed: it was removed so that no agent picks it up again.
- **Agent memory stays empty.** All persistent context lives in this repo.
- **Don't clutter.** Create a file only when it's needed. Scratch work goes outside the repo.
- **In repository content, write "Jules" and "agents," never "I."** Many agents and sessions write these documents, and a first person means nothing to the next reader. In conversation, talk normally.
