# Debt

> Ledger of shortcuts taken and work deferred. Every entry has a repayment condition.
> Record debt **when it is incurred**, not later ([AGENTS.md](../AGENTS.md)). Mark repaid entries done; don't delete them.

| ID  | Incurred   | What we owe                                   | Why we took the shortcut                          | Repay when                                |
| --- | ---------- | --------------------------------------------- | ------------------------------------------------- | ------------------------------------------ |
| D-1 | 2026-06-11 | ~~No version control — changes are unrecoverable~~ **REPAID 2026-06-16 (DEC-032)** — git adopted for distribution; .gitignore excludes the venv + large spike binaries | User chose to defer git adoption at project start  | Done |
| D-2 | 2026-06-12 | Agent loop has no automated end-to-end test — smoke test was manual and costs API money per run; REPL path untested interactively | Real-turn tests need cost/auth management we don't have yet | Roadmap M3 (eval harness) defines cheap regression turns |
| D-3 | 2026-06-15 | Ablation task suite (v1) too easy — every task has a trivial optimal fix, so conditions don't diverge and results saturate below the measurement floor; no evidence yet on tool/knowledge value | Built the simplest tasks first to validate the pipeline; pipeline works, tasks don't | Redesign task suite per DEC-020 v2 requirements (harder fixes, runtime above floor, plausibly need tools/knowledge) |
| D-4 | 2026-06-16 | Agent prompt loads BOTH axis knowledge files always (green/energy.md + green/tokens.md), so a pure power task still carries token advice — mild self-contradiction of the token-frugality mission | Per-task axis selection needs to know the task's axis before building the prompt; not trivial in the current CLI | Add axis detection or a CLI/flag so only the needed axis loads (DEC-022 intent) |
| D-5 | 2026-06-16 | Token proxy verified only against a local fake upstream, never a real LLM provider — TLS SNI to api.anthropic.com, 429 handling, auth-header pass-through, real chunked/SSE framing all unverified | Real-provider tests cost API money + need credentials we haven't set up in CI | Run one real measured call against a live provider; add to a manual/credentialed test tier (relates to D-2) |
