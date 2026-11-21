# Documents

Canonical docs. A listed doc is canonical unless its row says it is a draft, research, notes, or otherwise not validated by Jules; then it is input, never direction. Say the status in plain words. If a doc isn't listed here, it isn't canonical.

The Status cell is read by the tools. Leave it empty unless one of these applies:

- `validated Dn`: Jules validated the doc by that decision. It cannot change until its Status says `under revision`.
- `under revision Dn`: architecture reopened it by that decision. It is not a basis for new work.
- `derived Dn`: agents wrote it from the specification Dn validated, and it passed independent review against it. It is direction as far as it agrees with that specification, which governs where they differ.

| Doc | Purpose | Status |
|---|---|---|
| [AGENTS.md](AGENTS.md) | Instructions for agents |
| [CLAUDE.md](CLAUDE.md) | Points Claude Code to AGENTS.md |
| [DOCUMENTS.md](DOCUMENTS.md) | This index |
| [DECISIONS.md](DECISIONS.md) | Validated decisions |
