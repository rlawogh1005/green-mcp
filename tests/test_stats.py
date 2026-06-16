"""Tests for the statistics module (Welch t-test + incomplete beta). Pure, no hardware.

Validated against known values so the energy verdict rests on a correct test, not folklore.
"""

import math

import pytest

from green_mcp.stats import (
    betai, student_t_two_sided_p, welch_ttest, welch_ttest_components, combine_stdev,
)


def test_betai_known_values():
    # I_0.5(a,a) = 0.5 by symmetry
    assert betai(2, 2, 0.5) == pytest.approx(0.5, abs=1e-9)
    assert betai(5, 5, 0.5) == pytest.approx(0.5, abs=1e-9)
    assert betai(1, 1, 0.3) == pytest.approx(0.3, abs=1e-9)  # I_x(1,1) = x


def test_student_t_two_sided_p_reference():
    # t=2.776 at dof=4 is the two-sided 0.05 critical value
    assert student_t_two_sided_p(2.776, 4) == pytest.approx(0.05, abs=1e-3)
    # t=0 → p=1 (no difference)
    assert student_t_two_sided_p(0.0, 10) == pytest.approx(1.0, abs=1e-9)
    # large t → tiny p
    assert student_t_two_sided_p(10.0, 8) < 1e-4


def test_welch_clear_difference_is_significant():
    a = [100.0, 101.0, 99.0, 100.5, 99.5]
    b = [50.0, 51.0, 49.0, 50.5, 49.5]
    r = welch_ttest(a, b)
    assert r is not None
    assert r.p_value < 0.001
    assert r.mean_diff == pytest.approx(50.0, abs=0.5)


def test_welch_overlapping_is_not_significant():
    a = [100.0, 90.0, 110.0, 95.0, 105.0]   # mean 100, big spread
    b = [98.0, 92.0, 108.0, 94.0, 103.0]    # mean ~99, overlaps heavily
    r = welch_ttest(a, b)
    assert r is not None
    assert r.p_value > 0.05  # cannot distinguish within the noise


def test_welch_needs_two_per_arm():
    assert welch_ttest([1.0], [2.0, 3.0]) is None


def test_combine_stdev_quadrature():
    assert combine_stdev(3.0, 4.0) == pytest.approx(5.0, abs=1e-9)


def test_components_reduces_to_welch_without_extra():
    # with no extra SE, the components test must match the plain Welch test
    a = [100.0, 101.0, 99.0, 100.5, 99.5]
    b = [50.0, 51.0, 49.0, 50.5, 49.5]
    plain = welch_ttest(a, b)
    comp = welch_ttest_components(a, b)
    assert comp.p_value == pytest.approx(plain.p_value, abs=1e-9)
    assert comp.std_error == pytest.approx(plain.std_error, abs=1e-9)


def test_idle_uncertainty_widens_se_and_raises_p():
    # tiny load scatter would look hugely significant; a large idle SE must dilute that
    a = [100.0, 100.1, 99.9, 100.0, 100.0]
    b = [95.0, 95.1, 94.9, 95.0, 95.0]
    tight = welch_ttest_components(a, b)
    with_idle = welch_ttest_components(a, b, extra_se_a=3.0, extra_dof_a=3,
                                       extra_se_b=3.0, extra_dof_b=3)
    assert with_idle.std_error > tight.std_error      # idle uncertainty entered the SE
    assert with_idle.p_value > tight.p_value          # ...and made the verdict less certain
