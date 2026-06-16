# AGENTS.md — Working Rules for This Repository

These rules apply to every agent (and human) working in this repository.
Their single purpose: **continuity** — no session may leave the project in a state the next session cannot reconstruct.

## Session protocol (mandatory)

### On session start
1. Read [Navigator.md](Navigator.md). It routes you to everything else.
2. Read [docs/Status.md](docs/Status.md). It tells you what was in progress, what was last finished, and what comes next.
3. Only then start working. Do not begin a task that contradicts Status.md without flagging it.

### While working
- **Made a decision?** Record it in [docs/Decisions.md](docs/Decisions.md) immediately — what was decided and why. Decisions that live only in a conversation are lost decisions.
- **Took a shortcut, deferred something, or left something half-done?** Record it in [docs/Debt.md](docs/Debt.md) immediately, with the condition under which it must be repaid.
- **Plans changed?** Update [docs/Roadmap.md](docs/Roadmap.md).

### On task completion or session end
1. Update [docs/Status.md](docs/Status.md): move finished work to *Last done*, set *Now* and *Next up* truthfully.
2. If any document was added, removed, or changed its purpose: update [Navigator.md](Navigator.md) in the same breath. **A document not listed in Navigator.md does not exist.**

## Document conventions

- All documents are written in **English**.
- Use absolute dates (`2026-06-11`), never relative ones ("yesterday", "last week").
- Navigator.md entries are one line per document: path, one-sentence purpose, and a "read when" hint.
- Keep documents lean. A document that restates another document is debt.

## Current constraints

- **Git is adopted** (since 2026-06-16, DEC-032 — for distribution). Commit meaningful units; do not
  commit large binaries (the spike installer/LHM bundle are gitignored). Commit/push only when the
  user asks.
- **LLM is Claude.** Do not design for multi-provider abstraction (for the *agent*; the token
  measurer is deliberately provider-neutral toward the *target* program's LLM).

## Communication rule: assume the reader does NOT share your context

The user flagged this directly (2026-06-12): reports were accumulating cognitive debt by
assuming "if I know it, they know it." Rules:

- **Define every term the first time it appears in a conversation** — including terms you
  yourself introduced earlier (a name you coined yesterday is jargon today).
- **Never cite an internal label bare.** "DEC-014" means nothing by itself; write
  "the decision to keep the SDK swappable (DEC-014)". Same for file names, module names,
  and milestone numbers.
- **Report in terms of what the user can see or do**, not in terms of internal structure.
  "이제 터미널에서 에이전트와 대화할 수 있다" beats "REPL이 wired됐다".
- **Periodically re-ground.** After a stretch of dense work, restate where the project is
  in plain language before moving on. Don't wait to be asked.

## Guiding questions (ask constantly — of yourself, and of the user)

Before reaching for a tool, adding a step, or building anything, ask:

1. **Does this tool fit the essence of the work?** A tool that is merely available is not a tool that belongs.
2. **Is this tool essential?** If the goal is reachable without it, drop it.
3. **Is the process too complex? Can it be simplified?** Complexity must justify itself every time.
4. **Is this necessary to achieve the goal?** If you can't answer with the goal in one sentence, stop.

These questions outrank momentum. Raising them with the user mid-work is encouraged, not an interruption.

## Scope rules

- Follow [North Star.md](North%20Star.md). Work that doesn't serve it needs explicit user approval.
- YAGNI: do not create documents, folders, or abstractions for needs that haven't materialized. Navigator.md absorbs growth; restructure only when it visibly strains.
