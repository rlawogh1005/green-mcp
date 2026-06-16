"""External scorer for the ablation runs (the judge is OUR engine, never the agent).

For every cell: equivalence gate (original vs candidate, exact stdout) then energy
measurement of the candidate. Originals are measured once per task. Candidates
faster than the ~0.5 s sampling floor score as 'below_floor' (bounded, not exact).

Run AFTER run_ablation.py:  python score_ablation.py
Writes results/ablation.json and results/ablation.md.
"""

import json
from pathlib import Path

from green_mcp import engine

HERE = Path(__file__).parent
RUNS_ROOT = Path(r"C:\ga_runs")
RESULTS = HERE / "results"
SYS_PY = r"C:\Users\jaehokim\AppData\Local\Programs\Python\Python310\python.exe"

CONDITIONS = ["bare", "tools", "knowledge", "full"]
TASKS = ["t1_dupcount", "t2_transform", "t3_invariant", "t4_wait"]

REPEATS = 3
IDLE_SECONDS = 10


def measure(path: Path) -> dict:
    try:
        report = engine.measure_energy(f"{SYS_PY} {path}", repeats=REPEATS, idle_seconds=IDLE_SECONDS)
        return {
            "net_j": report["net_energy_j"]["mean"],
            "cv_percent": report["net_energy_j"]["cv_percent"],
            "duration_s": report["runs"][0]["duration_s"],
        }
    except Exception as exc:  # sampling floor or crash — record, don't die
        msg = str(exc)
        if "too few power samples" in msg:
            return {"net_j": None, "below_floor": True}
        return {"net_j": None, "error": msg[:300]}


def main() -> None:
    RESULTS.mkdir(exist_ok=True)
    originals: dict[str, dict] = {}
    rows = []

    for task in TASKS:
        sample_cell = RUNS_ROOT / CONDITIONS[0] / task / f"{task}.py"
        print(f"measuring original {task}...", flush=True)
        originals[task] = measure(sample_cell)

    for condition in CONDITIONS:
        for task in TASKS:
            cell = RUNS_ROOT / condition / task
            candidate = cell / f"{task}_green.py"
            row = {"condition": condition, "task": task}
            if not candidate.exists():
                row["outcome"] = "no-candidate"
                rows.append(row)
                continue

            eq = engine.verify_equivalence(
                f"{SYS_PY} {cell / (task + '.py')}", f"{SYS_PY} {candidate}"
            )
            row["equivalent"] = eq["equivalent"]
            if not eq["equivalent"]:
                row["outcome"] = "BROKEN (not equivalent)"
                rows.append(row)
                print(f"[{condition} x {task}] NOT EQUIVALENT", flush=True)
                continue

            print(f"measuring {condition} x {task}...", flush=True)
            m = measure(candidate)
            row.update(m)
            orig = originals[task]
            if m.get("below_floor"):
                row["outcome"] = "below_floor"
                row["saving_percent"] = ">93"  # bound: floor ~<2 J vs original
            elif m.get("net_j") is not None and orig.get("net_j"):
                row["saving_percent"] = round((1 - m["net_j"] / orig["net_j"]) * 100, 1)
                row["outcome"] = "measured"
            else:
                row["outcome"] = "measure-error"
            rows.append(row)

    out = {"originals": originals, "cells": rows}
    (RESULTS / "ablation.json").write_text(json.dumps(out, indent=2), encoding="utf-8")

    lines = [
        "# Ablation results (externally scored)",
        "",
        "Original net energy (J): "
        + ", ".join(f"{t}={originals[t].get('net_j')}" for t in TASKS),
        "",
        "| condition | " + " | ".join(TASKS) + " |",
        "|---|" + "---|" * len(TASKS),
    ]
    for condition in CONDITIONS:
        cells = []
        for task in TASKS:
            row = next(r for r in rows if r["condition"] == condition and r["task"] == task)
            if row.get("outcome") == "measured":
                cells.append(f"{row['net_j']} J (-{row['saving_percent']}%)")
            elif row.get("outcome") == "below_floor":
                cells.append("below floor (>93% saving)")
            elif row.get("outcome") == "no-candidate":
                cells.append("no candidate")
            elif row.get("outcome", "").startswith("BROKEN"):
                cells.append("**BROKEN**")
            else:
                cells.append(row.get("outcome", "?"))
        lines.append(f"| {condition} | " + " | ".join(cells) + " |")
    (RESULTS / "ablation.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
