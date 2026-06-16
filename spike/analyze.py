"""Analyze spike measurements: LHM and uProf, idle and load.

For each run: mean package power (W), sample count, duration (s), energy (J).
Then per scenario: mean / stdev across runs, and LHM vs uProf agreement.
"""
import csv
import glob
import os
import statistics as st

RESULTS = os.path.join(os.path.dirname(__file__), "results")


def lhm_run(path):
    """LHM CSV: t_ms,sensor,watts -> (mean_w, duration_s, n)."""
    times, watts = [], []
    with open(path, newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            if row["sensor"] == "Package":
                t, w = int(row["t_ms"]), float(row["watts"])
                if w > 0:  # first sample(s) before sensor warm-up read 0
                    times.append(t)
                    watts.append(w)
    if len(watts) < 5:
        return None
    dur = (times[-1] - times[0]) / 1000
    return st.mean(watts), dur, len(watts)


def uprof_run(dirpath):
    """uProf timechart.csv: find RecordId header, read socket0-package-power."""
    candidates = glob.glob(os.path.join(dirpath, "**", "timechart.csv"), recursive=True)
    if not candidates:
        return None
    path = max(candidates, key=os.path.getmtime)  # newest, in case of rerun subdirs
    with open(path, encoding="utf-8-sig", errors="replace") as f:
        lines = f.read().splitlines()
    header_idx = next((i for i, l in enumerate(lines) if l.startswith("RecordId")), None)
    if header_idx is None:
        return None
    header = [h.strip() for h in lines[header_idx].split(",")]
    try:
        col = next(i for i, h in enumerate(header) if "package-power" in h)
    except StopIteration:
        return None
    watts = []
    for line in lines[header_idx + 1:]:
        parts = line.split(",")
        if len(parts) <= col or not parts[0].strip().isdigit():
            continue
        try:
            watts.append(float(parts[col]))
        except ValueError:
            continue
    if len(watts) < 5:
        return None
    dur = len(watts) * 0.1  # 100 ms interval
    return st.mean(watts), dur, len(watts)


def report(name, runs):
    print(f"\n## {name}")
    means = []
    for label, r in runs:
        if r is None:
            print(f"  {label}: NO USABLE DATA")
            continue
        mean_w, dur, n = r
        print(f"  {label}: {mean_w:6.2f} W mean | {dur:5.1f} s | {n} samples | {mean_w * dur:7.1f} J")
        means.append(mean_w)
    if len(means) >= 2:
        cv = st.stdev(means) / st.mean(means) * 100
        print(f"  -> across runs: {st.mean(means):.2f} W mean, stdev {st.stdev(means):.2f} W (CV {cv:.1f}%)")
    return means


if __name__ == "__main__":
    lhm_idle = [(os.path.basename(p), lhm_run(p)) for p in sorted(glob.glob(os.path.join(RESULTS, "lhm_idle_*.csv")))]
    lhm_load = [(os.path.basename(p), lhm_run(p)) for p in sorted(glob.glob(os.path.join(RESULTS, "lhm_load_*.csv")))]
    up_idle = [(os.path.basename(p), uprof_run(p)) for p in sorted(glob.glob(os.path.join(RESULTS, "uprof_idle_*")))]
    up_load = [(os.path.basename(p), uprof_run(p)) for p in sorted(glob.glob(os.path.join(RESULTS, "uprof_load_*")))]

    li = report("LHM idle", lhm_idle)
    ll = report("LHM load", lhm_load)
    ui = report("uProf idle", up_idle)
    ul = report("uProf load", up_load)

    print("\n## Cross-tool agreement (mean of run-means)")
    for scen, a, b in (("idle", li, ui), ("load", ll, ul)):
        if a and b:
            ma, mb = st.mean(a), st.mean(b)
            print(f"  {scen}: LHM {ma:.2f} W vs uProf {mb:.2f} W -> diff {abs(ma - mb):.2f} W ({abs(ma - mb) / mb * 100:.1f}%)")
    if ll and li:
        print(f"\n## Load vs idle separation (LHM): {st.mean(ll):.2f} W vs {st.mean(li):.2f} W "
              f"-> delta {st.mean(ll) - st.mean(li):.2f} W")
