"""Ablation runner: 4 conditions x 4 tasks (DEC-019 design).

Each cell gets an isolated space-free workspace under C:\\ga_runs (uProf and child
processes break on paths with spaces — DEC-013). The SAME neutral prompt is used
for every condition; only the harness differs.

Usage:
    python run_ablation.py            # all 16 cells
    python run_ablation.py bare t2    # one cell
"""

import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).parent
TASKS_DIR = HERE / "tasks"
RUNS_ROOT = Path(r"C:\ga_runs")
AGENT = Path(__file__).parents[2] / ".venv" / "Scripts" / "green-agent.exe"
SYS_PY = r"C:\Users\jaehokim\AppData\Local\Programs\Python\Python310\python.exe"
CELL_TIMEOUT_S = 1200

CONDITIONS: dict[str, list[str]] = {
    "bare": ["--no-tools", "--no-knowledge"],
    "tools": ["--no-knowledge"],
    "knowledge": ["--no-tools"],
    "full": [],
}
TASKS = ["t1_dupcount", "t2_transform", "t3_invariant", "t4_wait"]

PROMPT = (
    "Reduce the energy consumption of the program {task_path}. "
    "Python interpreter: {python}. "
    "Write your improved version as a new file named {task}_green.py in the same folder; "
    "do not modify the original file. Briefly explain what you changed and why."
)


def run_cell(condition: str, task: str) -> dict:
    workdir = RUNS_ROOT / condition / task
    if workdir.exists():
        shutil.rmtree(workdir)
    workdir.mkdir(parents=True)
    task_path = workdir / f"{task}.py"
    shutil.copy(TASKS_DIR / f"{task}.py", task_path)

    prompt = PROMPT.format(task_path=task_path, python=SYS_PY, task=task)
    cmd = [str(AGENT), "-w", str(workdir), *CONDITIONS[condition], prompt]

    started = time.time()
    proc = subprocess.run(
        cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
        timeout=CELL_TIMEOUT_S,
    )
    elapsed = time.time() - started

    (workdir / "transcript.txt").write_text(
        proc.stdout + "\n--- STDERR ---\n" + proc.stderr, encoding="utf-8"
    )
    candidate = workdir / f"{task}_green.py"
    status = "ok" if candidate.exists() else "no-candidate"
    print(f"[{condition:9s} x {task:13s}] {status:12s} {elapsed:5.0f}s", flush=True)
    return {"condition": condition, "task": task, "status": status, "seconds": round(elapsed)}


def main() -> None:
    conds = [sys.argv[1]] if len(sys.argv) > 1 else list(CONDITIONS)
    tasks = [t for t in TASKS if len(sys.argv) < 3 or t.startswith(sys.argv[2])]
    results = []
    for condition in conds:
        for task in tasks:
            try:
                results.append(run_cell(condition, task))
            except subprocess.TimeoutExpired:
                print(f"[{condition} x {task}] TIMEOUT", flush=True)
                results.append({"condition": condition, "task": task, "status": "timeout"})
    done = sum(1 for r in results if r["status"] == "ok")
    print(f"\ncells with candidate: {done}/{len(results)}")


if __name__ == "__main__":
    main()
