"""Green MCP Server tests. Parser/engine math run against REAL spike CSVs (no hardware
needed); the full uProf round-trip is an opt-in integration test."""

import pathlib

import pytest

import sys

from green_mcp.parser import parse_timechart
from green_mcp._util import split_command as _split
from green_mcp.engine import energy_verdict, measure_energy, verify_equivalence
from green_mcp.power.amd_uprof import UPROF_CLI
from green_mcp.power.detect import detect_backend, describe_host

PY = f'"{sys.executable}"'  # venv python lives under a path with a space

FIXTURES = pathlib.Path(__file__).parent / "fixtures"


def test_parse_idle_fixture():
    trace = parse_timechart(FIXTURES / "timechart_idle.csv")
    # spike ground truth: idle ~6-11 W package power over ~19 s
    assert 4 < trace.mean_watts < 15
    assert 17 < trace.duration_s < 22
    assert len(trace.watts) > 150
    assert trace.energy_joules == pytest.approx(trace.mean_watts * trace.duration_s)


def test_parse_load_fixture():
    trace = parse_timechart(FIXTURES / "timechart_load.csv")
    # spike ground truth: load ~15 W over ~30 s, ~440 J gross
    assert 12 < trace.mean_watts < 20
    assert 25 < trace.duration_s < 40
    assert 350 < trace.energy_joules < 600


def test_load_uses_more_power_than_idle():
    idle = parse_timechart(FIXTURES / "timechart_idle.csv")
    load = parse_timechart(FIXTURES / "timechart_load.csv")
    assert load.mean_watts > idle.mean_watts


def test_parse_rejects_garbage(tmp_path):
    bad = tmp_path / "timechart.csv"
    bad.write_text("not,a,timechart\n1,2,3\n")
    with pytest.raises(ValueError):
        parse_timechart(bad)


def test_split_handles_windows_paths():
    argv = _split(r'C:\Users\x\python.exe C:\ga_spike\workload.py 100')
    assert argv[0].endswith("python.exe")
    assert argv[-1] == "100"


def _report(values):
    import statistics
    m = statistics.mean(values)
    sd = statistics.stdev(values) if len(values) > 1 else 0.0
    return {"net_energy_j": {"values": values, "mean": round(m, 1), "stdev": round(sd, 2)}}


def test_energy_verdict_clear_win():
    # tight, clearly separated → b significantly lower, ~50% saving
    v = energy_verdict(_report([100.0, 101.0, 99.0, 100.5, 99.5]),
                       _report([50.0, 51.0, 49.0, 50.5, 49.5]))
    assert v["significant"] is True
    assert v["lower_energy"] == "b"
    assert v["saving_percent"] == pytest.approx(50.0, abs=1.0)


def test_energy_verdict_within_noise_is_no_difference():
    # means differ ~4% but spreads overlap → not significant AND below the 5% floor
    v = energy_verdict(_report([100.0, 90.0, 110.0, 95.0, 105.0]),
                       _report([98.0, 92.0, 108.0, 94.0, 103.0]))
    assert v["significant"] is False
    assert v["lower_energy"] == "none"
    assert v["saving_percent"] == 0.0


def _report_with_idle(values, idle_se_j, idle_dof):
    r = _report(values)
    r["net_energy_j"]["idle_se_j"] = idle_se_j
    r["net_energy_j"]["idle_dof"] = idle_dof
    return r


def test_idle_se_in_report_reaches_the_verdict():
    """End-to-end at the engine boundary: idle_se_j carried in the report must inflate the
    verdict's standard error and p (the N1 'present-but-non-functional' regression guard)."""
    a = [100.0, 100.1, 99.9, 100.0, 100.0]
    b = [90.0, 90.1, 89.9, 90.0, 90.0]                                   # 10% lower, clears the floor
    tight = energy_verdict(_report(a), _report(b))                       # no idle uncertainty
    with_idle = energy_verdict(_report_with_idle(a, 4.0, 3),
                               _report_with_idle(b, 4.0, 3))
    assert tight["significant"] is True                                  # naive: clear win
    assert with_idle["std_error_j"] > tight["std_error_j"]               # idle SE entered the test
    assert with_idle["p_value"] > tight["p_value"]                       # ...and diluted certainty
    assert with_idle["significant"] is False                             # honestly inconclusive


def test_escalation_boundary_is_sidak_for_two_independent_looks():
    import math as _m

    from green_mcp.engine import ALPHA_SEQUENTIAL
    # Šidák: two independent looks each at ALPHA_SEQUENTIAL give family-wise error exactly 0.05
    assert ALPHA_SEQUENTIAL == pytest.approx(1 - _m.sqrt(1 - 0.05), abs=1e-9)
    assert 1 - (1 - ALPHA_SEQUENTIAL) ** 2 == pytest.approx(0.05, abs=1e-9)


def test_split_handles_quoted_paths_with_spaces():
    argv = _split(r'"C:\Program Files\Python\python.exe" script.py')
    assert argv[0] == r"C:\Program Files\Python\python.exe"
    assert argv[1] == "script.py"


def test_verify_equivalence_accepts_identical_outputs():
    report = verify_equivalence(f'{PY} -c "print(6*7)"', f'{PY} -c "print(42)"')
    assert report["equivalent"] is True
    assert report["cases"][0]["exit_codes"] == {"a": 0, "b": 0}


def test_verify_equivalence_rejects_different_outputs():
    report = verify_equivalence(f'{PY} -c "print(41)"', f'{PY} -c "print(42)"')
    assert report["equivalent"] is False
    assert report["cases"][0]["first_difference"] is not None


def test_verify_equivalence_rejects_different_exit_codes():
    report = verify_equivalence(
        f'{PY} -c "raise SystemExit(1)"', f'{PY} -c "raise SystemExit(0)"'
    )
    assert report["equivalent"] is False


def test_verify_equivalence_input_battery():
    # Both echo stdin → equivalent across an input battery; one truncating → caught
    echo = f'{PY} -c "import sys; sys.stdout.write(sys.stdin.read())"'
    head = f'{PY} -c "import sys; sys.stdout.write(sys.stdin.read()[:3])"'
    same = verify_equivalence(echo, echo, stdin_inputs=["abc", "hello", ""])
    assert same["equivalent"] is True and same["inputs_tested"] == 3
    diff = verify_equivalence(echo, head, stdin_inputs=["abc", "hellooo"])
    assert diff["equivalent"] is False  # diverges on the longer input


def test_detector_picks_a_backend_on_this_host():
    """This machine is AMD+Windows+uProf, so a backend must be found and it must be verified."""
    backend = detect_backend()
    assert backend is not None, "no power backend detected on the dev machine"
    assert backend.name == "amd-uprof"
    assert backend.verified is True


def test_describe_host_reports_energy_availability():
    host = describe_host()
    assert host["energy_available"] is True
    assert host["backend"] == "amd-uprof"
    assert host["os"] == "Windows"


def test_green_mcp_is_independent():
    """DEC-016: green_mcp must be mountable anywhere — no agent/SDK imports."""
    import ast

    src = pathlib.Path(__file__).parent.parent / "src" / "green_mcp"
    for py in src.rglob("*.py"):
        tree = ast.parse(py.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module]
            for name in names:
                assert not name.startswith(("green_agent", "claude_agent_sdk")), (
                    f"{py} couples green_mcp to the agent"
                )


@pytest.mark.skipif(not UPROF_CLI.exists(), reason="AMD uProf not installed")
@pytest.mark.integration
def test_measure_energy_real(tmp_path):
    """Real measurement round-trip (~30 s). Run with: pytest -m integration"""
    import sys

    script = tmp_path / "burn.py"  # tmp_path is space-free on this machine
    script.write_text("s=0\nfor i in range(80_000_000): s+=i*i\nprint(s%97)\n")
    report = measure_energy(f'"{sys.executable}" {script}', repeats=2, idle_seconds=5,
                            idle_repeats=2, warmup=0)
    assert report["runs"][0]["samples"] > 10
    assert isinstance(report["net_energy_j"]["mean"], float)  # signed now
    assert report["scope"]["backend"] == "amd-uprof"
    assert report["gross_energy_j"]["mean"] > 0
