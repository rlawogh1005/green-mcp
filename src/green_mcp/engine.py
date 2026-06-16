"""Energy measurement methodology, written once on top of whatever backend the host provides.

Reworked 2026-06-16 after two PhD reviews (Green Software Engineering + Control Engineering).
Key changes from the naive version:
- Energy comes from the backend's AUTHORITATIVE value (counter integral / trapezoidal), not
  mean-power x duration (parser.py / backends).
- Idle baseline is measured with REPEATS and BRACKETS the load block (before and after), so its
  thermal drift is averaged rather than taken once on a cold chip; its variance is propagated into
  the reported uncertainty (it is the dominant noise term).
- A warm-up load run is discarded.
- Net energy is SIGNED (no max(.,0) clamp) — a workload that idles the CPU below baseline reads
  negative, which is real information; clamping a noisy near-zero estimate biases it upward.
- The comparison verdict is a Welch two-sample t-test (stats.py), not a "gap > 3x stdev" heuristic,
  with optional auto-escalation (add repeats) when the result is borderline.
Boundary is CPU package (+DRAM on RAPL where present); GPU and rest-of-system are excluded and the
report says so. Numbers from different backends are NOT comparable.
"""

from __future__ import annotations

import math
import statistics
import subprocess
import time
from typing import Any

from green_mcp import stats
from green_mcp._util import ENERGY_TIMEOUT_S, split_command
from green_mcp.power.base import BackendUnavailable, PowerBackend
from green_mcp.power.detect import detect_backend

WORKLOAD_TIMEOUT_S = ENERGY_TIMEOUT_S
PRACTICAL_FLOOR_PCT = 5.0   # ignore wins smaller than this even if statistically significant
ALPHA_SINGLE = 0.05         # one look (no escalation)
# Escalation takes a fresh, INDEPENDENT second sample (not accumulated), so the two looks are
# independent. The Šidák boundary 1-sqrt(1-0.05) hits family-wise error EXACTLY 0.05 for two
# independent looks (Pocock's 0.0294 is for correlated accumulating looks → ~0.058 here).
ALPHA_SEQUENTIAL = 1.0 - math.sqrt(1.0 - 0.05)   # = 0.02532...


class MeasurementError(RuntimeError):
    pass


def _backend() -> PowerBackend:
    backend = detect_backend()
    if backend is None:
        raise MeasurementError(
            "No power measurement backend is available on this host (no reachable CPU power "
            "sensor — VM, locked-down machine, or unsupported platform). The energy axis is "
            "unavailable here; do not estimate joules."
        )
    return backend


def _split(command: str) -> list[str]:
    try:
        return split_command(command)
    except ValueError as exc:
        raise MeasurementError(str(exc)) from exc


def _scope(backend: PowerBackend) -> dict[str, Any]:
    return {
        "backend": backend.name,
        "verified": backend.verified,
        "measures": "CPU package energy" + (" + DRAM where present" if backend.name == "linux-rapl" else ""),
        "excludes": "GPU/iGPU, rest-of-system (VRM/PSU/cooling), and — being energy not carbon — "
                    "grid carbon intensity and embodied carbon",
        "caveats": "numbers are NOT comparable across backends; 'verified' means the I/O works and "
                   "repeatability was shown, not cross-validated accuracy vs a wall power meter",
    }


def measure_energy(
    command: str,
    repeats: int = 5,
    idle_seconds: int = 10,
    idle_repeats: int = 4,
    warmup: int = 1,
) -> dict[str, Any]:
    """Measure the energy a command consumes. Returns a JSON-friendly report.

    net energy per run = gross_run_energy - idle_mean_power x run_duration (SIGNED).
    Reported uncertainty (se_mean) combines the load-run scatter AND the standard error of the
    idle baseline (idle_stdev/sqrt(K) x duration) — the dominant term — and that idle uncertainty
    is also carried to the comparison test, not just the report.
    """
    if not 1 <= repeats <= 20:
        raise MeasurementError("repeats must be 1..20")
    backend = _backend()
    argv = _split(command)

    started = time.time()
    try:
        # Bracket the load block SYMMETRICALLY with idle measurements (half before, half after)
        # to average out thermal drift across the load window.
        before = idle_repeats // 2 or 1
        after = idle_repeats - before
        idle_powers = [backend.sample(seconds=idle_seconds).mean_watts for _ in range(before)]

        # warm-up runs are measured but discarded (the chip is still settling)
        for _ in range(warmup):
            backend.sample(command=argv)

        load_runs: list[dict[str, Any]] = []
        gross_joules: list[float] = []
        durations: list[float] = []
        for _ in range(repeats):
            trace = backend.sample(command=argv)
            gross_joules.append(trace.energy_joules)
            durations.append(trace.duration_s)
            load_runs.append({
                "duration_s": round(trace.duration_s, 2),
                "mean_package_watts": round(trace.mean_watts, 2),
                "gross_energy_j": round(trace.energy_joules, 1),
                "samples": len(trace.watts),
            })

        idle_powers += [backend.sample(seconds=idle_seconds).mean_watts for _ in range(after)]
    except BackendUnavailable as exc:
        raise MeasurementError(str(exc)) from exc

    k = len(idle_powers)
    idle_mean = statistics.mean(idle_powers)
    idle_stdev = statistics.stdev(idle_powers) if k > 1 else 0.0

    net_joules = [g - idle_mean * d for g, d in zip(gross_joules, durations)]  # SIGNED
    mean_net = statistics.mean(net_joules)
    mean_dur = statistics.mean(durations)
    n = len(net_joules)
    run_stdev = statistics.stdev(net_joules) if n > 1 else 0.0
    # Standard error of the mean. idle term = SE of the idle mean (idle_stdev / sqrt(K)) scaled to
    # joules by the run duration. This is a between-run common offset, so it belongs in the SE of
    # the MEAN, and is passed to the verdict (not just shown as CV).
    idle_se_j = mean_dur * idle_stdev / math.sqrt(k) if k > 0 else 0.0
    load_se = run_stdev / math.sqrt(n) if n > 0 else 0.0
    se_mean = stats.combine_stdev(load_se, idle_se_j)
    # CV is only meaningful when the mean is resolvable from zero; near a zero crossing it explodes.
    consistent_with_zero = abs(mean_net) < 2 * se_mean if se_mean > 0 else (mean_net == 0)
    cv = (round(se_mean / abs(mean_net) * 100, 2)
          if mean_net and not consistent_with_zero else None)

    return {
        "command": command,
        "scope": _scope(backend),
        "idle_baseline_watts": {"mean": round(idle_mean, 2), "stdev": round(idle_stdev, 2),
                                 "samples": k},
        "runs": load_runs,
        "gross_energy_j": {"mean": round(statistics.mean(gross_joules), 1)},
        "net_energy_j": {
            "mean": round(mean_net, 1),
            "values": [round(v, 1) for v in net_joules],   # signed, for the t-test
            "run_stdev": round(run_stdev, 2),
            "se_mean": round(se_mean, 2),
            "idle_se_j": round(idle_se_j, 3),
            "idle_dof": k - 1,
            "cv_percent": cv,
            "consistent_with_zero": consistent_with_zero,
        },
        "methodology": f"{repeats} load repeats (+{warmup} warm-up discarded), {k} idle samples "
                       f"bracketing the load; energy is the backend's authoritative integral; net "
                       f"is signed; idle SE (idle_stdev/sqrt(K) x duration) propagated into se_mean "
                       f"AND the comparison test. Backend: {backend.name}.",
        "wall_time_s": round(time.time() - started, 1),
    }


def energy_verdict(report_a: dict, report_b: dict, alpha: float = ALPHA_SINGLE) -> dict[str, Any]:
    """Two-sample t-test on the per-run net energies, with the idle-baseline uncertainty folded
    INTO the test's standard error (not just the CV). Declares a winner only when significant
    (p < alpha) AND the effect exceeds the practical floor (5%). 'none' otherwise."""
    na = report_a["net_energy_j"]
    nb = report_b["net_energy_j"]
    a_mean, b_mean = na["mean"], nb["mean"]
    tt = stats.welch_ttest_components(
        na["values"], nb["values"],
        extra_se_a=na.get("idle_se_j", 0.0), extra_dof_a=na.get("idle_dof", 0),
        extra_se_b=nb.get("idle_se_j", 0.0), extra_dof_b=nb.get("idle_dof", 0),
    )
    rel = abs(a_mean - b_mean) / max(abs(a_mean), abs(b_mean)) * 100 if max(abs(a_mean), abs(b_mean)) else 0.0

    if tt is None:
        return {"lower_energy": "none", "significant": False, "reason": "need >=2 repeats per side",
                "saving_percent": 0.0}
    significant = tt.p_value < alpha and rel > PRACTICAL_FLOOR_PCT
    winner = ("a" if a_mean < b_mean else "b") if significant else "none"
    return {
        "lower_energy": winner,
        "significant": significant,
        "p_value": round(tt.p_value, 4),
        "alpha": alpha,
        "dof": round(tt.dof, 1),
        "mean_diff_j": round(tt.mean_diff, 1),
        "std_error_j": round(tt.std_error, 2),   # includes idle uncertainty
        "saving_percent": round(rel, 1) if significant else 0.0,
        "note": "Welch t-test on per-run net energy with idle uncertainty folded into the standard "
                f"error; winner only if p<{alpha} AND effect>5%. Verify functional equivalence "
                "separately.",
    }


def compare_energy(
    command_a: str,
    command_b: str,
    repeats: int = 5,
    idle_seconds: int = 10,
    auto_escalate: bool = True,
) -> dict[str, Any]:
    """Measure two commands and report which uses less energy, with a real significance test.

    If auto_escalate and the first look is inconclusive but the means differ by >5%, take ONE more
    look at a fresh, larger INDEPENDENT sample. Each look is tested at the Šidák 2-look boundary
    (~0.0253), which holds the family-wise Type-I error at exactly 0.05 for two independent looks —
    not the inflated rate of naive optional stopping.
    """
    alpha = ALPHA_SEQUENTIAL if auto_escalate else ALPHA_SINGLE
    report_a = measure_energy(command_a, repeats=repeats, idle_seconds=idle_seconds)
    report_b = measure_energy(command_b, repeats=repeats, idle_seconds=idle_seconds)
    verdict = energy_verdict(report_a, report_b, alpha=alpha)

    escalated = False
    if auto_escalate and not verdict["significant"]:
        am, bm = report_a["net_energy_j"]["mean"], report_b["net_energy_j"]["mean"]
        rel = abs(am - bm) / max(abs(am), abs(bm), 1e-9) * 100
        if rel > PRACTICAL_FLOOR_PCT:  # practically interesting but statistically unresolved
            bigger = min(repeats * 2, 20)
            report_a = measure_energy(command_a, repeats=bigger, idle_seconds=idle_seconds)
            report_b = measure_energy(command_b, repeats=bigger, idle_seconds=idle_seconds)
            verdict = energy_verdict(report_a, report_b, alpha=alpha)
            escalated = True

    return {"a": report_a, "b": report_b, "verdict": {**verdict, "escalated": escalated}}


def verify_equivalence(
    command_a: str,
    command_b: str,
    stdin_inputs: list[str] | None = None,
) -> dict[str, Any]:
    """Run both commands and compare stdout + exit code. The functional-equivalence gate.

    By default a single no-stdin run (smoke test). Pass `stdin_inputs` to run an input BATTERY:
    both commands are fed each input and ALL must match — the stronger evidence the review asked
    for. Still stdout+exit-code only; for full rigor run the project's own test suite.
    """
    inputs = stdin_inputs if stdin_inputs is not None else [None]
    cases = []
    all_equivalent = True
    for idx, stdin_text in enumerate(inputs):
        outs = {}
        for label, command in (("a", command_a), ("b", command_b)):
            proc = subprocess.run(
                _split(command), capture_output=True, text=True, timeout=WORKLOAD_TIMEOUT_S,
                input=stdin_text, stdin=None if stdin_text is not None else subprocess.DEVNULL,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            outs[label] = proc
        a, b = outs["a"], outs["b"]
        eq = a.returncode == b.returncode and a.stdout == b.stdout
        all_equivalent = all_equivalent and eq
        case = {"input_index": idx, "equivalent": eq,
                "exit_codes": {"a": a.returncode, "b": b.returncode},
                "stdout_bytes": {"a": len(a.stdout), "b": len(b.stdout)}}
        if not eq:
            case["first_difference"] = _first_diff(a.stdout, b.stdout)
            case["stderr_tail"] = {"a": a.stderr[-200:], "b": b.stderr[-200:]}
        cases.append(case)

    return {
        "equivalent": all_equivalent,
        "inputs_tested": len(inputs),
        "cases": cases,
        "note": ("single-input smoke test; pass stdin_inputs for an input battery, or run the "
                 "project's tests for full equivalence" if len(inputs) == 1
                 else f"{len(inputs)}-input battery on stdout+exit code"),
    }


def _first_diff(a: str, b: str):
    if a == b:
        return None
    for i, (ca, cb) in enumerate(zip(a, b)):
        if ca != cb:
            return {"position": i, "a": a[i:i + 60], "b": b[i:i + 60]}
    return {"note": "one output is a prefix of the other", "len_a": len(a), "len_b": len(b)}
