"""Tests for the per-backend pure logic (DEC-024).

The hardware I/O of linux-rapl / macos-powermetrics is UNVERIFIED (no Linux/Mac sensor on
the dev machine). But their parsing/conversion math is pure and testable with synthetic data —
which is exactly the part most likely to harbor a units/wraparound bug. We verify what we can.
"""

import pytest

from green_mcp.parser import PowerTrace, trapezoid_energy
from green_mcp.power.linux_rapl import energy_series_to_trace, is_measured_domain
from green_mcp.power.macos_powermetrics import parse_powermetrics
from green_mcp.power.base import BackendUnavailable


# ---- Linux RAPL energy-counter → PowerTrace ----

def test_rapl_constant_power_single_domain():
    # 10 W for 1 s = 10 J = 10_000_000 uJ; sampled every 0.1 s → 1_000_000 uJ/step
    energies = [[i * 1_000_000 for i in range(11)]]        # one domain
    times = [i * 0.1 for i in range(11)]                   # 0 .. 1.0 s
    trace = energy_series_to_trace(energies, times, max_ranges_uj=[2**32])
    assert isinstance(trace, PowerTrace)
    assert trace.mean_watts == pytest.approx(10.0, abs=1e-6)
    assert trace.duration_s == pytest.approx(1.0, abs=1e-6)
    assert trace.energy_joules == pytest.approx(10.0, abs=1e-3)


def test_rapl_handles_counter_wraparound():
    # counter goes 800k -> wraps -> 200k: corrected delta = (200k-800k)+1M = 400k uJ / 0.1s = 4 W
    trace = energy_series_to_trace([[800_000, 200_000]], [0.0, 0.1], max_ranges_uj=[1_000_000])
    assert trace.mean_watts == pytest.approx(4.0, abs=1e-6)


def test_rapl_multi_socket_independent_wrap():
    # Two sockets with DIFFERENT ranges; socket 0 wraps, socket 1 doesn't. Each must be
    # corrected against its own range — the bug the old summed-then-corrected code had.
    dom0 = [900_000, 100_000]   # wraps: corrected delta = 200_000 (range 1_000_000)
    dom1 = [0, 500_000]         # no wrap: delta = 500_000 (range 2_000_000)
    trace = energy_series_to_trace([dom0, dom1], [0.0, 0.1], max_ranges_uj=[1_000_000, 2_000_000])
    # total corrected delta = 200_000 + 500_000 = 700_000 uJ / 0.1 s = 7 W
    assert trace.mean_watts == pytest.approx(7.0, abs=1e-6)


def test_rapl_rejects_too_few_samples():
    with pytest.raises(BackendUnavailable):
        energy_series_to_trace([[5]], [0.0], max_ranges_uj=[2**32])


# ---- RAPL domain classification: the psys double-count fix ----

def test_domain_classifier_accepts_package_and_dram():
    assert is_measured_domain("package-0") is True
    assert is_measured_domain("package-1") is True
    assert is_measured_domain("dram") is True


def test_domain_classifier_rejects_psys_and_subdomains():
    # psys is a SUPERSET (package+dram+igpu); summing it would ~double the energy
    assert is_measured_domain("psys") is False
    assert is_measured_domain("core") is False
    assert is_measured_domain("uncore") is False


# ---- trapezoid integrator hardening ----

def test_trapezoid_basic():
    # constant 10 W over 2 s = 20 J
    assert trapezoid_energy([10.0, 10.0, 10.0], [0.0, 1.0, 2.0]) == pytest.approx(20.0)


def test_trapezoid_raises_on_non_monotonic_time():
    with pytest.raises(ValueError):
        trapezoid_energy([10.0, 20.0, 30.0], [0.0, 1.0, 0.5])  # time goes backwards


def test_trapezoid_skips_duplicate_timestamp():
    # a zero-width interval contributes nothing; result equals the clean 2-interval integral
    assert trapezoid_energy([10.0, 20.0, 20.0, 40.0], [0.0, 1.0, 1.0, 2.0]) == pytest.approx(
        trapezoid_energy([10.0, 20.0, 40.0], [0.0, 1.0, 2.0]))


# ---- macOS powermetrics text → watts ----

def test_powermetrics_parses_cpu_power_lines():
    sample = """\
*** Sampled system activity ***
CPU Power: 1500 mW
GPU Power: 200 mW
CPU Power: 1800 mW
CPU Power: 1650 mW
"""
    watts = parse_powermetrics(sample)
    assert watts == [1.5, 1.8, 1.65]


def test_powermetrics_empty_when_no_power_lines():
    assert parse_powermetrics("no power data here\nDVFS stuff\n") == []


def test_powermetrics_tolerates_label_variants():
    sample = "Package Power: 3000 mW\nCombined Power: 2500 mW\n"
    assert parse_powermetrics(sample) == [3.0, 2.5]
