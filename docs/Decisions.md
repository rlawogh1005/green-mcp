# Decisions

> ADR-lite log. Newest entries at the top. A decision not recorded here was never made.
> Format: ID, date, decision, reason. Superseded decisions get struck through with a pointer to their replacement.

## DEC-035 — 2026-07-27 — Real-provider token validation (repays D-5); two real bugs found and fixed

Ran the token measurer against a **live LLM provider** for the first time — NVIDIA NIM
(`https://integrate.api.nvidia.com/v1`, OpenAI-compatible, `meta/llama-3.1-8b-instruct`), driven by
the real `openai` SDK reading `OPENAI_BASE_URL` exactly as the README claims a measurable target must.
Ground truth = the `usage` the provider handed the target's own SDK, written to a file by the target
and compared against Green's independently-parsed totals. Two runs: 3 non-streaming (single JSON body)
and 2 streaming (SSE). **Both match exactly, including totals** — 3 calls → 132 in / 7 out / 139 total,
2 calls → 86 / 5 / 91.

The exercise paid for itself twice over — the local fake upstream could not have caught either bug:

1. **The proxy dropped the upstream's path prefix.** `upstream` was parsed for host/port/scheme only,
   so `https://host/v1` + the client's `/chat/completions` forwarded as `/chat/completions` → 404 on
   every call, and the run would have reported a confident **0 tokens**. Most real OpenAI-compatible
   endpoints (NVIDIA NIM, gateways) live under `/v1`, so this made the token axis unusable against
   almost every real provider. Fixed by re-attaching `urlsplit(upstream).path`; unit-tested with a
   fake upstream that 404s outside its prefix.

2. **Cached tokens were double-counted.** The two providers mean OPPOSITE things by their cache
   fields: Anthropic's `input_tokens` **excludes** `cache_read_input_tokens`/`cache_creation_input_tokens`
   (total input is the sum), while OpenAI's `prompt_tokens` **includes**
   `prompt_tokens_details.cached_tokens`. We added both unconditionally, so NVIDIA's real 139 tokens
   were reported as **203 — a 46% over-count**, and every OpenAI-shaped provider was affected.
   Proven from the provider's own arithmetic: `prompt 42 + completion 2 = total 44` with
   `cached_tokens: 16`, so cached is inside prompt.

   Fixed by normalizing to **one** meaning: `input_tokens` is the FULL input, and cache_creation /
   cache_read / reasoning are a **breakdown** of it, never an addition — the same treatment
   `reasoning_tokens` already got. So `total = input + output`, which is exactly what the provider
   calls the total. Anthropic's numbers are folded in at parse time and its totals are unchanged;
   OpenAI-shaped numbers stop being inflated. Regression tests pin both shapes plus the real NVIDIA body.

Version bumped **0.1.0 → 0.1.1** (`pyproject.toml`, `server.json`): the published 0.1.0 reports
inflated token totals against every OpenAI-compatible provider, which is a measurement lie and the
one thing this project must not ship. Also added `.env` to `.gitignore` — it held a real provider key
and was untracked only by luck.

Residual (new debt D-6): only an OpenAI-*compatible* provider was exercised, so the Anthropic `usage`
shape is still fake-upstream-only, and 429/rate-limit behavior remains unverified.

**0.1.2 (same day) — registry ownership marker.** 0.1.1 shipped to PyPI, then reading the registry's
package-types spec before running `mcp-publisher` revealed a blocker: the registry proves you own a
PyPI package by finding the literal string `mcp-name: io.github.rlawogh1005/green-mcp` in the package
README — and it reads the README **as published on PyPI**, not the one on GitHub. Putting it in the
repo alone does nothing; it has to be inside an uploaded release, and PyPI forbids re-uploading a
version. So the marker went into `README.md` (HTML comment, top) and the release became 0.1.2.
Verified by extracting `METADATA`/`PKG-INFO` from the built wheel and sdist and asserting the marker
is in the description PyPI will actually serve. `deploy/REGISTRY.md` now documents the trap and the
prebuilt-Windows-binary install (this machine has no pipx/Homebrew/Go).

## DEC-024 — 2026-06-16 — Power measurement: generalized backend abstraction + hardware detection

Supersedes DEC-023's "graceful degradation = omit energy tools off-AMD". Better: make energy TRAVEL
like tokens by modularizing the measurer into hardware-specific backends behind one interface, with
a detector that picks the right backend for the host at runtime.

Structure: `power/base.py` (interface: available() / measure(command) -> PowerTrace), `power/detect.py`
(probe OS + CPU vendor -> choose backend), and one module per backend. The methodology layer (idle
baseline, repeats, net energy) sits ABOVE the backend, written once. The MCP `measure_energy` calls
the selected backend.

Backends by platform: Windows+AMD = uProf (VERIFIED, our machine); Linux (Intel/AMD) =
/sys/class/powercap or perf (no driver); macOS = powermetrics; Windows+Intel = RAPL driver.
Graceful degradation is demoted to the LAST-RESORT fallback (no backend available at all — VMs,
locked-down machines) — energy axis simply absent there.

Honesty constraint (load-bearing): I can only VERIFY the backend for hardware I have (AMD/Windows).
Other backends will be written but marked UNVERIFIED until validated on that hardware — shipping
untested measurement code as "working" would violate the measure-not-estimate principle. So: build
interface + detector + AMD backend now (a low-risk re-placement of working code); add and verify
other backends as hardware becomes available.

## DEC-034 — 2026-06-19 — Post-publish hardening (Phase 1): registry manifest, real-code case study

Working the "harden the public release" backlog after publishing to PyPI/GitHub:
- **ⓐ** LICENSE copyright holder set to `rlawogh1005` (was a placeholder).
- **ⓑ** MCP registry manifest `server.json` written to verified spec (namespace
  `io.github.rlawogh1005/green-mcp`, PyPI package, stdio transport) + `deploy/REGISTRY.md` guide.
  Publishing needs the user's GitHub login (`mcp-publisher`), so it's a documented hand-off.
- **ⓓ Real-code case study (measured, both sides above the floor)**: manual summation loop vs
  `sum(range)` at N=150M. Equivalence-verified, then `compare_energy` → original 89.4 J (CV 6.6%)
  vs green 34.0 J (CV 2.33%), **62.0% saving**, Welch p=0.0018 (< Šidák 0.0253), no escalation.
  Documented in `docs/case-study-energy.md`. This answers the "only works on toys" doubt with a real
  measured number on both sides — the rigorous methodology in action.
- **ⓒ Real-provider token validation (D-5)**: validation script prepared
  (`C:\ga_spike\validate_tokens_openai.py`, local-only); the user runs it with their own
  OPENAI_API_KEY (key stays local) and reports the JSON. Pending the user's run.

## DEC-033 — 2026-06-22 — Pre-public cleanup: untrack dev artifacts, anonymize fixtures

Before making the repo public, scanned for secrets (none — no keys/tokens/emails) and found the OS
username embedded in machine-specific absolute paths across dev/research artifacts.
Chose cleanup (path "B"):
- Untracked `spike/` and `experiments/` (47 files; `git rm --cached`, kept on local disk) and
  gitignored them — measurement-spike and ablation scratch with hardcoded paths and raw data, not
  product source. Findings remain recorded in Decisions; the runs are reproducible.
- Anonymized the username in the two test fixtures (`tests/fixtures/timechart_*.csv` uProf headers —
  the parser never reads those header lines, so safe); 58 tests still pass.
- Updated Navigator to mark spike/experiments as local-only.
- Verified zero username occurrences and zero secrets remain in tracked files. Repo is public-ready.

## DEC-032 — 2026-06-16 — Git adopted; publishing as GitHub + PyPI (reverses DEC-006)

User chose distribution path B (GitHub + PyPI), which requires reversing the "no git" decision
(DEC-006) and repaying Debt D-1. Findings and setup:
- **PyPI name**: `green-agent` is TAKEN; `green-mcp` is free and matches the command users mount, so
  the distribution name is **green-mcp** (import packages green_mcp/green_agent and the console
  scripts are unchanged). Changeable before the actual upload.
- Added LICENSE (MIT — the standard permissive choice for a tool meant to be plugged everywhere;
  copyright holder is a placeholder the author should set), root README.md, .gitignore (excludes the
  340MB venv and the 127MB uProf installer + LHM binaries — those are fetched on demand, not source).
- pyproject gains `readme`/`license`; wheel rebuilds as green_mcp-0.1.0.
- **GitHub is not strictly required for PyPI**, but IS effectively required for MCP-registry listing
  and trust, so path B (repo + PyPI) is the right "register as an adapter" completion.
- What this environment can do: git init + commit, license/readme/name prep, build rehearsal. What
  needs the user's credentials (documented in deploy/PUBLISHING.md, not done blindly): create the
  GitHub repo + push, PyPI API token + `twine upload` (TestPyPI first).

## DEC-031 — 2026-06-16 — Cross-IDE distribution kit (Core 2 of DEC-023)

Packaged the Green MCP server as a standalone pluggable adapter:
- **Standalone install**: core deps reduced to `mcp` only; the Claude Agent SDK moved to an optional
  `agent` extra. Verified by building a wheel and installing it in a CLEAN venv with no
  claude-agent-sdk — `green-mcp` imports and advertises all 6 tools over stdio. So an IDE can mount
  the measurement server without dragging in the agent. `green-agent` CLI degrades with a clear
  "install green-agent[agent]" message if the SDK is absent.
- **Mount configs** for the four target IDEs, with formats VERIFIED from their docs (not guessed):
  Claude Code `.mcp.json`, Cursor `.cursor/mcp.json`, Codex `~/.codex/config.toml` (TOML
  `[mcp_servers.green]`), Antigravity `~/.gemini/config/mcp_config.json`. All in `deploy/`.
- **deploy/README.md**: install → mount → optional knowledge-drop, plus the graceful-degradation
  rule (tokens everywhere; energy only where a backend exists) and an honest scope/validation note.
- **deploy/PUBLISHING.md**: PyPI + MCP-registry steps, honestly flagged as needing credentials,
  a final name check, and git (Debt D-1) before actually publishing — so this kit makes it
  mountable now, and publishing is a documented, credentialed follow-up rather than done blindly.

## DEC-030 — 2026-06-16 — Third PhD review: CONVERGED (A−); closed the last 3 minors

Third independent review by both PhDs: grade **A−**, verdict **CONVERGED**. They reproduced the
Welch/Student-t and 4-component Satterthwaite math against scipy to machine precision, confirmed N1
is genuinely fixed (idle SE actually moves the p-value: e.g. a tight win at p=4.6e-14 correctly
becomes p=0.28 once a 3 J idle SE is folded in), and found no new regressions. Three non-blocking
minors remained; closed all:

- **Šidák escalation boundary.** The escalation takes a fresh INDEPENDENT second sample, so Pocock's
  0.0294 (for correlated accumulating looks) gave FWER ~0.058. Switched to the Šidák boundary
  `1−sqrt(1−0.05) ≈ 0.0253`, which holds family-wise error at exactly 0.05 for two independent looks.
- **Engine-level N1 test.** Added a test asserting that idle_se_j carried in a measure_energy report
  actually inflates the verdict's standard error and p (guards the "present-but-non-functional"
  regression at the engine boundary, not just the stats unit).
- **Boundary-constant test.** Pinned ALPHA_SEQUENTIAL = Šidák so a future revert to 0.05 is caught.

58 tests, AMD integration green. The three-round expert review (C+ → B/B+ → A− CONVERGED) is closed;
the measurement methodology is scientifically defensible and verified against scipy twice over.

## DEC-029 — 2026-06-16 — Second PhD re-review: fix the regressions the overhaul introduced

The re-review lifted grades (Green SE C+ → B+/A−, Control C+ → B) and verified the Welch/Student-t
math against scipy to machine precision and DEC-028 as accurate. But it found the overhaul itself
introduced two serious problems and a few edges. Fixed all:

- **N1 (Critical) — idle uncertainty reached only the CV, not the verdict.** The propagated idle
  variance fed `cv_percent` but the t-test ran on per-run nets that all share one idle_mean, so the
  dominant between-arm idle error was invisible to the decision — a "present but non-functional"
  fix. Now `stats.welch_ttest_components` folds each arm's idle standard error into the test's
  standard error with a 4-component Welch–Satterthwaite dof. A new test proves idle uncertainty
  widens the SE and raises p.
- **N2 (Major) — auto-escalation was optional stopping** (two looks at α=0.05 → inflated false
  "winner" rate, biased toward fake savings). Now both looks use the Pocock 2-look boundary
  (α=0.0294) so family-wise error stays ~0.05.
- **Green #1 (High) — RAPL `psys` double-count.** Domains were classified by colon-depth, so the
  `psys` platform domain (a superset of package+DRAM+iGPU) was summed alongside `package-0`,
  ~doubling energy. Now a pure, unit-tested classifier (`is_measured_domain`) accepts only
  `package-*` and `dram`, rejecting `psys`/core/uncore.
- **M1.1 — idle SE scale** corrected to `idle_stdev/sqrt(K)` (standard error of the mean, was
  overstating by √K). Report now distinguishes `run_stdev` (dispersion) from `se_mean`
  (uncertainty of the mean) and flags `consistent_with_zero` near a zero crossing (fixes the
  exploding-CV artifact).
- **N3 — trapezoid integrator** now raises on a non-monotonic timestamp (dt<0) instead of silently
  corrupting the integral; duplicate timestamps (dt==0) skip cleanly.
- **Symmetric idle bracket** (default idle_repeats 3→4, split 2-before/2-after). powermetrics
  "real timestamps" claim qualified to "assumed-uniform spacing".

Tests 49 → 56. AMD integration green. The verified AMD path was sound throughout; these fixes
harden the estimator/statistics and the (unverified) RAPL backend.

## DEC-028 — 2026-06-16 — Measurement methodology overhaul (two PhD reviews: Green SE + Control)

Two independent expert reviews (Green Software Engineering, Control Engineering) both graded the
methodology C+ and converged on the same root flaws. Fixed all of them:

Estimator (both reviews' Critical #1): the energy estimator was `mean_power x duration`, which on
RAPL discarded the exact hardware energy integral and re-derived it with sampling jitter. Now
`PowerTrace` carries an **authoritative** energy — RAPL sums the counter deltas directly
(multi-wrap, multi-socket safe), sampled backends (uProf, powermetrics) integrate **trapezoidally**
against real timestamps. Watts series is diagnostic-only. `parser.py` raises instead of fabricating
a duration on bad timestamps.

Bias & uncertainty (Control C2/M1/M2, Green C2/m10): idle baseline now measured with repeats that
**bracket** the load block (before + after) to average thermal drift; a **warm-up run is
discarded**; net energy is **signed** (removed the `max(.,0)` clamp that biased near-zero readings
upward ~0.4σ and hid race-to-idle wins); idle variance is **propagated** into the reported CV (it's
the dominant noise term, was previously invisible).

Significance (both Critical/Major): replaced the `gap > 3x stdev` heuristic with a **Welch
two-sample t-test** (new `stats.py`, pure stdlib via a regularized-incomplete-beta Student-t CDF,
validated against known t-values). Winner only if p<0.05 AND effect>5%. `compare_energy`
**auto-escalates** (more repeats) on a borderline result — the variance-reduction the control review
asked of the loop.

Boundary & honesty (Green C3/M4/M6/m9): RAPL now also sums the **DRAM** domain; every report carries
a **scope** block (what's measured, what's excluded, "not comparable across backends", "verified ≠
accuracy-validated"). North Star / energy.md / tokens.md corrected: we measure **CPU package
energy**, not carbon (carbon = energy × grid intensity + embodied — not computed); tokens are a
**cost/usage proxy**, not joules.

Token observability (Control m4): `usage.py` now captures **cache** (creation/read) and **reasoning**
tokens as separate line items — the modern cost-dominant fields it silently missed.

Equivalence gate (Green m8): `verify_equivalence` gained an optional **stdin input battery** (all
inputs must match), not just a single-input smoke test.

Tests: 40 → 49 (new stats tests against reference t-values, cache/reasoning extraction, input
battery, signed-net + scope assertions). AMD integration still green — the overhaul preserved the
verified path. Defaults raised to repeats=5, idle_repeats=3, warmup=1.

## DEC-027 — 2026-06-16 — Refactor pass acting on the third-party review

Ran an independent critical code review (graded B−: strong architecture/boundaries, but the
"measure, never estimate" principle had soft spots at the I/O edges). Acted on the findings:

Correctness/honesty (the "silent measurement lies"):
- **Token proxy rewritten** (proxy.py): real chunk-by-chunk streaming relay (the old code buffered
  the whole response while the docstring claimed streaming — code now matches claim); gzip/deflate
  decompression before counting (a real provider compressing the body would have been counted as
  0 tokens — silent undercount); 502 emitted only if no headers were sent yet (was double-sending a
  status line); `Connection: close` framing (fixes keep-alive/length desync); **in-flight drain** so
  totals() waits for the post-delivery count of the target's final call (was a real undercount race).
- **compare_energy now applies the noise rule** (engine.py `energy_verdict`): a winner is declared
  only when the gap exceeds 3x the larger run-to-run stdev; within noise → "none", not a fake saving.
- **RAPL multi-socket wraparound fixed** (linux_rapl.py): per-domain correction against each
  counter's own range (was summing then correcting — wrong on 2-socket boxes).

Cleanup: deduped `_split` and the subprocess timeouts into `green_mcp/_util.py`; moved unused
ruff/radon/psutil out of runtime deps into an optional `analysis` extra; fixed the pyproject
description (it promised static/dynamic analysis we haven't built); removed dead `BASE_PROMPT`;
made the security-critical write-confinement test run synchronously (was `async`, would silently
skip without pytest-asyncio).

Tests: 34 → 40, now covering the previously-untested edges — gzip response, SSE response
end-to-end, upstream-down, RAPL multi-socket, and the verdict significance logic. AMD integration
test still green (refactor preserved the verified path).

Honestly still open (deferred, recorded as Debt D-5): the token proxy has still only been run
against a local fake upstream, never a real provider (TLS SNI, 429s, auth pass-through unverified);
Linux/macOS power backends remain `verified=False`.

## DEC-026 — 2026-06-16 — Token measurer built and verified end-to-end (the universal axis)

Built the token axis (DEC-021 made real). `green_mcp/tokens/`: `usage.py` (pure provider-neutral
extraction — Anthropic + OpenAI shapes, JSON + SSE), `proxy.py` (non-blocking reverse proxy: forward
each call to the real upstream, deliver the response to the target FIRST, then count `usage` off the
delivery path), `observer.py` (`measure_tokens` / `compare_tokens` — run the target with its LLM
base-url env var pointed at the proxy), and MCP tools on the green server.

Unlike the energy backends, this is **fully verified on the dev machine**: stdlib-only proxy tested
END-TO-END against a local fake upstream (no API cost) — a target making 3 calls was measured at
exactly 3 calls / 300 input / 75 output tokens. Pure extractor unit-tested both shapes/transports.
34 tests total.

Properties delivered: provider-neutral (any HTTP LLM API; name the base-url env var + upstream),
non-blocking (count after delivery, never gate the call), hardware-free (works on every machine —
so this is the payload that makes cross-IDE distribution worth doing, per DEC-023). v1 limits:
target must read a base-url env var (most SDKs do); SSE usage parsing handles the known
Anthropic/OpenAI shapes.

## DEC-025 — 2026-06-16 — Linux RAPL + macOS powermetrics backends added (written, unverified)

Added two backends so energy travels beyond AMD/Windows: `linux_rapl.py` (reads
/sys/class/powercap energy counters — covers Intel AND AMD Zen on kernel ≥5.11, no driver) and
`macos_powermetrics.py` (Apple's built-in sampler, needs root). Both `verified=False` — they
CANNOT be validated on the dev machine (Windows; its WSL2 has no powercap, no Mac available).

Honesty split applied: the unverifiable part is the sensor I/O; the verifiable part — units,
counter-wraparound correction (RAPL), output parsing (powermetrics) — is factored into pure
functions and unit-tested with synthetic data (6 new tests). So the math most likely to hide a
bug is proven; only the live read is pending hardware. `power/VERIFICATION.md` is the checklist to
flip `verified=True` on real metal, mirroring DEC-013's AMD validation.

## DEC-023 — 2026-06-16 — The two core remaining axes: token measurer, then cross-IDE distribution

User set the focus: the remaining core work is (1) the token measurer and (2) distributing the
green MCP server as an adapter usable in VS Code/Claude Code extension, Cursor, Antigravity, Codex.

Load-bearing coupling that sets the order: **energy measurement is machine-bound (uProf + this AMD
CPU + Windows); token measurement is hardware-free and provider-neutral.** So the token measurer is
the payload that makes a distributed adapter worth anything on most users' machines — energy won't
run there. Therefore: build the token measurer FIRST, then distribute the whole.

Distribution policy — **graceful degradation**: the server advertises only the tools that work on
the host. Token tools everywhere; energy tools only where uProf is present (today the server errors
when uProf is missing — change that to silently omitting the energy tools). No remote-measurement
design for now (YAGNI); revisit if users actually need energy numbers on incompatible machines.

Distribution is mostly packaging + per-IDE MCP config (pipx-installable; .mcp.json and equivalents).
Risk: each IDE may have its own integration gotchas (Claude Code already surfaced four — DEC-017).
Smoke-test in one extra IDE early.

## DEC-021 — 2026-06-16 — Token efficiency as a second Green axis (provider-neutral, non-blocking)

Decided to add **token/LLM efficiency** as a first-class axis alongside power (the user's "토큰 절약도"
question, sense B: measure & reduce the TARGET program's LLM token use — not the host agent's own
tokens, which MCP cannot see). Rationale: a token is datacenter energy + money, so this is the same
Green mission applied to LLM-using software.

Key design decisions:
1. **No new measurer built from scratch** — unlike power (CPU sensors = hardware, had to wrap uProf),
   token usage already exists in every LLM provider's response `usage`, plus libraries (tokencost,
   OpenTelemetry GenAI). The token measurer is a thin capture of an existing signal.
2. **Provider-neutral** — the MCP server mounts in Codex/Cursor/Antigravity/etc., whose targets call
   OpenAI/Anthropic/local models. The measurer must not assume any one provider. (Capture via a
   forward-immediately proxy reading `usage`, and/or OTel signals; tokenizer pre-counting is an
   estimate, labeled as such.)
3. **Non-blocking async-observer principle (user directive):** measurement must never be a blocking
   gate in the LLM call path. Tokens can be observed out-of-band because a token's COUNT is
   path-independent — latency slows the program but does NOT corrupt the count (the opposite of power,
   where overhead corrupts joules). So the token measurer forwards calls immediately and aggregates
   off the critical path; the agent reads totals AFTER the run. Generalized rule for both axes:
   "measurement must not slow/block the measured program; make it async where the metric allows,
   minimal-overhead where it doesn't (power)."

Consequence for the knowledge layer: Green.md splits by axis (DEC-022) so token-efficiency advice
isn't loaded — burning tokens — during a pure power task.

## DEC-022 — 2026-06-16 — Green.md splits into a router + per-axis knowledge files

Green.md grew toward bloat (user flagged it) and loading all of it on every task contradicts our own
token-efficiency mission. Split: `Green.md` becomes a thin router; `green/energy.md` holds the power
taxonomy/procedure (moved from the old Green.md); `green/tokens.md` holds the token taxonomy/procedure
(new). The agent loads only the axis a task needs. Eats our own dog food: the doc structure practices
the token frugality it preaches.

## DEC-020 — 2026-06-15 — Ablation v1: infra works, experiment failed to discriminate (honest negative result)

Ran the 4-condition x 4-task ablation (bare / tools / knowledge / full). The harness infra is
sound — 16 cells ran, candidates scored externally by our engine, all 16 candidates functionally
equivalent (zero broken refactors, even in the bare condition). **But the experiment cannot answer
its own question: it does not discriminate between conditions.**

Why it failed (this is about the EXPERIMENT, not the agent):
- **Ceiling/floor saturation:** 12 of 16 candidates optimized so well they finished under the
  ~0.5 s measurement floor — so bare / tools / knowledge / full all read identically as
  "below floor (>93%)". Every planted-waste task had an O(1) closed form or a one-line fix that
  pure reasoning finds *without* tools or knowledge. Tasks too easy → conditions collapse.
- **The one measurable task (t4_wait) gave noisy/confusing numbers:** tools CV=169% (unusable —
  needs more repeats/longer workload), and the net-over-idle metric makes the *correct* sleep-based
  fix read as "0.0 J / -100%" (genuine best result, but presents like a bug).

What v1 DID establish: the runner + external scorer + isolation + equivalence gate all work, and
the agent preserves functional equivalence across all conditions. What it did NOT establish: any
evidence about the marginal value of tools or knowledge — the whole point.

Redesign requirements for v2 (recorded as Debt D-3): tasks whose optimal fix is (a) NOT a trivial
closed form, (b) leaves candidate runtime comfortably above the floor (~2-10 s), and (c) plausibly
requires tools or knowledge to find — so conditions can actually diverge. Also: a metric for
busy-wait-class tasks that doesn't collapse to 0, and ≥5 repeats on short candidates.

## DEC-019 — 2026-06-13 — Refactoring capability + ablation switches shipped

Refactoring: the agent now has Write/Edit, governed by a permission policy that confines writes
to the workspace directory (`green-agent -w DIR`), with a conduct rule: never modify the original;
write candidates as new files so both versions stay runnable for the equivalence gate.

Ablation switches (the user's 4-condition comparison needs only these, not the harness kit):
`--no-tools` (no green MCP) and `--no-knowledge` (no Green.md) on the CLI / `build_options`.
Conditions: bare / tools-only / knowledge-only / full. Scoring is always external (our engine).

Demo (full condition): given v_loop.py, the agent diagnosed taxonomy #1+#2, wrote the Gauss
closed-form as v_loop_green.py (original untouched), passed the equivalence gate, hit the
instrument's ~0.5 s sampling floor on the O(1) version — and handled it honestly: measured the
original (66.2 J, CV 1.9%), created a measurable intermediate (sum(range), 17.0 J → 74.3%
measured saving), and reported the closed form as "below instrument floor — any figure would be
an unmeasured estimate." Exactly the discipline the harness exists to produce.

Known limitation recorded: measurements below ~0.5 s runtime are unmeasurable (sampling floor);
the agent works around it by symmetric workload scaling per prompt rules.

## DEC-018 — 2026-06-13 — Green.md knowledge layer shipped and demonstrated

Green.md (repo root) is deliverable #2 of DEC-016: first principles (energy = power x time; work
elimination), a 6-class diagnosis taxonomy grounded in SE principles (algorithmic complexity,
interpreter overhead, redundant computation, data/memory behavior, I/O & waiting, concurrency
misuse), the 7-step refactor procedure with a functional-equivalence GATE and a 3x-noise claim
threshold, and harness-mode rules for code-generating projects. Wiring: the agent's system prompt
embeds Green.md from the repo root (single source of truth); `verify_equivalence` was added to the
green MCP server so the equivalence gate is executable without granting shell access.

Demonstrated end-to-end: given two equivalent summation implementations, the agent read the code,
hypothesized taxonomy #2, ran the equivalence gate, measured 43.3 J vs 11.8 J (72.7% saving),
applied the noise rule (7x stdev), flagged its own borderline CV honestly, and explained the
mechanism via first principles (same power, 4x less time = work elimination).

## DEC-017 — 2026-06-13 — Green MCP Server operational findings (debugged empirically)

Three failures found and fixed while taking the server from "tests pass" to "works end-to-end":

1. **uProf hard-crashes (0xC0000409, zero output) if `COMPUTERNAME` is missing.** The standard MCP python client strips most env vars from spawned servers. Bisected variable-by-variable; only COMPUTERNAME matters. Engine now restores it (plus Windows basics) defensively.
2. **uProf misbehaves when its parent has no console** (MCP servers are console-less). Fixed by spawning uProf with `CREATE_NO_WINDOW` (own hidden console) and `stdin=DEVNULL` (never inherits the MCP protocol pipe).
3. **Agent-side hang was the permission prompt**: headless agents can't answer permission prompts, so MCP tool calls waited forever. Fixed with a `can_use_tool` callback that auto-allows the declared tool surface and denies everything else with a reason. Plus: Korean Windows consoles (cp949) crash on model-emitted characters — CLI now forces UTF-8 output.

Verified end-to-end 2026-06-13: agent → green MCP → uProf → "12.2 J, CV 3.81%" reported with full measurement discipline. Lesson recorded: integration layers (env, console, permissions, encoding) need their own verification — unit tests on the engine caught none of these.

## DEC-016 — 2026-06-12 — Reframe: the deliverable is a pluggable Green harness, not a standalone agent

User insight: since the model (Claude) and the runtime (Agent SDK) are rented, "building the agent" IS "building the domain harness." Therefore the primary deliverables are:

1. **Green MCP Server** — a standalone MCP server exposing power measurement tools (`measure_energy`, `compare_energy`), wrapping uProf with our methodology. Mountable by ANY MCP client (our agent, Claude Code, other projects).
2. **Green.md** — the knowledge layer: what to measure, how to diagnose energy waste from software-engineering principles, and the refactor procedure (measure → diagnose → refactor → verify functional equivalence → re-measure to prove the gain).
3. The `green-agent` CLI is demoted to *packaging* — a default vessel carrying 1+2. Kept as the eventual seat of the own-runtime work (M5), not as the project's essence.

This also dissolves requirement #4 (granting other projects a low-power-codegen harness): the deliverable already IS a pluggable harness, so granting = distribution (mount the MCP server + drop Green.md into the project), not new development.

Agent use cases settled: measure ("how much energy?"), diagnose + propose (grounded in program principles), refactor (functionally equivalent, energy-cheaper, PROVEN by before/after measurement and output comparison), and harness-grant mode.

## DEC-015 — 2026-06-12 — Scaffold shape and first-loop choices

- src layout: `src/green_agent/{core, analyzers, quality}` + `tests/`. The DEC-014 seam is enforced by a test (`test_analyzers_and_quality_are_sdk_free`) that AST-parses analyzer/quality modules and fails on any SDK or core import.
- Conversational loop only pre-approves read-only tools (Read/Glob/Grep) — judging code requires reading it; nothing mutating until the analyzer layer defines its own tool surface.
- Default model `claude-opus-4-8`, overridable via `GREEN_AGENT_MODEL` (a turn costs ~$0.26 on Opus; switch to `claude-sonnet-4-6` for cheap conversations).
- System prompt hard rule: "never present an estimate as a measurement" — the North Star principle, enforced from the first turn even before tools exist.

## DEC-014 — 2026-06-12 — Claude Agent SDK is a starting point, not the destination

User directive: build on the Claude Agent SDK first, but plan to replace it with our own agent runtime later. Consequence for M2 code: keep SDK usage localized to the agent-core module (one seam, not a framework abstraction) so the swap stays cheap. The three analyzers and the quality model must not import or depend on SDK types. Replacement timing/scope is a future Roadmap item, not an M2 concern.

## DEC-013 — 2026-06-12 — Power measurement tool: AMD uProf (spike-verified)

The M2 measurement spike settled DEC-012's open question with data from this machine (8845HS, Windows 11):

- **uProf 5.3.518 works and is remarkably stable**: load runs (fixed-work Python workload, ~30 s) measured 14.98 / 14.96 / 14.97 W mean package power — CV 0.1%; energy 443.4 / 442.8 / 438.5 J — CV ~0.6%. Idle ≈ 6–10 W with CV 28.9% (idle is inherently noisy; first run right after install was an outlier).
- **LibreHardwareMonitor is rejected**: every power sensor (Package + 8 cores) read 0.000 W across all six elevated runs (~4800 samples). LHM's AMD power path does not function on this mobile APU.
- Methodology implications recorded in Architecture.md: fixed-work workloads give excellent repeatability; the idle baseline is the noisy component (use longer windows, discard warm-up runs).
- Operational constraint discovered: the project path contains a space, which broke child-process argument passing twice; measured workloads run from a space-free staging dir (C:\ga_spike in the spike).

## DEC-012 — 2026-06-11 — Measurement tool survey: uProf first candidate, CodeCarbon rejected as measurement substrate

User challenged the LHM-first choice ("investigate more — the first decision matters most"). Survey results:

- **CodeCarbon**: on Windows + AMD it does NOT measure — it estimates (50% of TDP from a CPU table, or a flat 85 W constant). Real measurement only via Linux RAPL or the discontinued Intel Power Gadget. Rejected as measurement substrate (violates North Star); may return later as a *carbon-accounting layer* fed by our measured joules.
- **Scaphandre (Windows)**: its kernel driver reads Intel MSR addresses only; no AMD Zen MSRs (0xC0010299–B). Ruled out on this AMD machine.
- **AMD uProf**: AMD's official profiler; power profiling supported on Windows via `AMDuProfCLI timechart --event power` with CSV output; supports Zen CPUs. Promoted to **first candidate** — official, scriptable, purpose-built. Caveat: community reports of timechart issues on some consumer Ryzen parts → spike must verify on the 8845HS.
- **LibreHardwareMonitor**: second candidate — open source, Ryzen package power on Windows, library/HTTP API.
- **HWiNFO**: most accurate sensor coverage by reputation, but closed source and shared-memory API is time-limited in the free tier. Third candidate / cross-check reference.

Note: on this machine all three viable tools read the same underlying SMU/MSR telemetry — the choice is about scriptability, license, and reliability, not different physics. Final pick is made by the M2 spike comparing uProf and LHM on a known workload (supersedes the candidate ordering in DEC-010; the "measured not estimated, Windows-native" principle of DEC-010 stands).

## DEC-011 — 2026-06-11 — First analysis target is Python code

Green Agent analyzes Python code first. Same ecosystem as the implementation keeps tool integration simplest (ruff, cProfile); interpreter overhead also makes energy differences visible. C/C++ and multi-language support are deferred until the pipeline works end to end.

## DEC-010 — 2026-06-11 — Power measurement: Windows-native, driver-based, measured not estimated

Measure on the dev machine (Windows 11, AMD Ryzen 7 8845HS / Zen 4) via a driver-based MSR reader (LibreHardwareMonitor as first candidate). Empirically verified 2026-06-11 that WSL2 exposes no powercap and no MSR — real measurement inside WSL2 is impossible. TDP-estimation models rejected (North Star requires actual measurement). LHM Zen 4 support must be verified by a measurement spike as the first M2 task. A dedicated Linux environment was considered and rejected for now as added complexity without a demonstrated precision need.

## DEC-009 — 2026-06-11 — Implementation language: Python

Python with the Claude Agent SDK. Richest measurement/analysis ecosystem (psutil, profilers, data handling) and the standard choice for research-flavored work. TypeScript rejected: weaker analysis tooling, no offsetting benefit here.

## DEC-008 — 2026-06-11 — Four guiding questions as a standing rule

User directive: constantly ask (and ask the user) — does the tool fit the essence of the work; is the tool essential; is the process too complex / can it simplify; is this necessary for the goal. Codified in AGENTS.md "Guiding questions". These outrank momentum and default workflows.

## DEC-007 — 2026-06-11 — CLAUDE.md as a thin auto-loaded entry point

Claude Code auto-loads `CLAUDE.md` at session start; without it nothing forces a fresh session to read Navigator.md, and the continuity guarantee fails. CLAUDE.md therefore exists only to forward to the AGENTS.md session protocol — all real content lives elsewhere.

## DEC-006 — 2026-06-11 — No git for now

Version control is deferred to Roadmap M4 by user choice. Tracked as Debt D-1. No git commands until then.

## DEC-005 — 2026-06-11 — Implementation language deferred

Python vs TypeScript vs Claude Agent SDK is undecided. Deciding it is Roadmap M1; no code or Architecture.md before that.

## DEC-004 — 2026-06-11 — Claude as the only LLM

The agent is built on Claude (Anthropic). No multi-provider abstraction (North Star non-goal).

## DEC-003 — 2026-06-11 — All documents in English

User choice; slightly better precision for agent work. Conversation with the user may be in Korean.

## DEC-002 — 2026-06-11 — Flat root + docs/ layout, Navigator as routing index

Core specs (North Star, AGENTS, Navigator) at root; state documents under `docs/`. A directory hierarchy (specs/state/decisions folders) was considered and rejected as premature for ~7 files. Navigator.md absorbs growth: one line per document with a "read when" hint, kept in sync by AGENTS.md rule.

## DEC-001 — 2026-06-11 — Development harness before runtime

Of the three harness senses (development = spec system, runtime = agent loop code, evaluation = quality measurement), build the development harness first. Specs must hold state before code exists; the success criterion is session-to-session continuity (what's in progress, what debt exists, what's next), which is a documentation-discipline problem, not a code problem. Runtime is M2, evaluation is M3.
