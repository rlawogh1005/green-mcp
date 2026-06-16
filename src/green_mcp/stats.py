"""Small statistics needed for an honest energy verdict — pure, stdlib-only, unit-tested.

The two PhD reviews (2026-06-16) flagged the old "gap > 3x stdev" rule as not a valid test for
small N: it compared a difference of means to a per-sample stdev (missing the /sqrt(N) standard
error), used max() instead of a pooled standard error, and ignored that an N=3 stdev is itself
~50%-uncertain. The fix is Welch's two-sample t-test with a real p-value, which needs the
regularized incomplete beta function (Student-t CDF) — implemented here (Numerical-Recipes
continued fraction) so we keep zero dependencies.
"""

from __future__ import annotations

import math
import statistics
from dataclasses import dataclass


def _betacf(a: float, b: float, x: float) -> float:
    MAXIT, EPS, FPMIN = 300, 3e-14, 1e-300
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < FPMIN:
        d = FPMIN
    d = 1.0 / d
    h = d
    for m in range(1, MAXIT + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < FPMIN:
            d = FPMIN
        c = 1.0 + aa / c
        if abs(c) < FPMIN:
            c = FPMIN
        d = 1.0 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < FPMIN:
            d = FPMIN
        c = 1.0 + aa / c
        if abs(c) < FPMIN:
            c = FPMIN
        d = 1.0 / d
        de = d * c
        h *= de
        if abs(de - 1.0) < EPS:
            break
    return h


def betai(a: float, b: float, x: float) -> float:
    """Regularized incomplete beta I_x(a, b)."""
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    lbeta = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
    bt = math.exp(lbeta + a * math.log(x) + b * math.log(1.0 - x))
    if x < (a + 1.0) / (a + b + 2.0):
        return bt * _betacf(a, b, x) / a
    return 1.0 - bt * _betacf(b, a, 1.0 - x) / b


def student_t_two_sided_p(t: float, dof: float) -> float:
    """Two-sided p-value of Student's t with `dof` degrees of freedom."""
    if dof <= 0:
        return 1.0
    x = dof / (dof + t * t)
    return betai(dof / 2.0, 0.5, x)


@dataclass
class TTestResult:
    t: float
    dof: float
    p_value: float
    mean_diff: float       # mean_a - mean_b
    std_error: float       # of the difference


def welch_ttest(a: list[float], b: list[float]) -> TTestResult | None:
    """Welch's two-sample t-test (unequal variances). Returns None if either arm has <2 points
    or zero variance in both (no dispersion to test)."""
    if len(a) < 2 or len(b) < 2:
        return None
    ma, mb = statistics.mean(a), statistics.mean(b)
    va, vb = statistics.variance(a), statistics.variance(b)
    na, nb = len(a), len(b)
    se = math.sqrt(va / na + vb / nb)
    diff = ma - mb
    if se == 0.0:
        # identical-variance-zero arms: difference is exact; treat any gap as decisive,
        # no gap as no difference.
        return TTestResult(t=math.inf if diff else 0.0, dof=na + nb - 2,
                           p_value=0.0 if diff else 1.0, mean_diff=diff, std_error=0.0)
    t = diff / se
    num = (va / na + vb / nb) ** 2
    den = (va / na) ** 2 / (na - 1) + (vb / nb) ** 2 / (nb - 1)
    dof = num / den if den > 0 else (na + nb - 2)
    return TTestResult(t=t, dof=dof, p_value=student_t_two_sided_p(t, dof),
                       mean_diff=diff, std_error=se)


def combine_stdev(*stdevs: float) -> float:
    """Combine independent standard deviations in quadrature (uncertainty propagation)."""
    return math.sqrt(sum(s * s for s in stdevs))


@dataclass
class _Component:
    """One independent variance contribution to a mean: variance (of the mean) + its dof."""
    var: float
    dof: float


def welch_ttest_components(
    a: list[float], b: list[float],
    extra_se_a: float = 0.0, extra_dof_a: float = 0.0,
    extra_se_b: float = 0.0, extra_dof_b: float = 0.0,
) -> TTestResult | None:
    """Two-sample t-test on means whose uncertainty has MULTIPLE independent sources.

    Beyond the within-arm scatter (load repeats), each arm's mean carries an extra standard error
    (here: the idle-baseline uncertainty, in the same units as the values). Per the Control review,
    that idle term is a between-arm error invisible to the raw values, so it must enter the test's
    standard error — not just a cosmetic CV. We combine variance-of-the-mean components in quadrature
    and use a 4-component Welch-Satterthwaite dof. Returns None if neither arm has >=2 points."""
    if len(a) < 2 or len(b) < 2:
        return None
    ma, mb = statistics.mean(a), statistics.mean(b)
    na, nb = len(a), len(b)
    comps_a = [_Component(statistics.variance(a) / na, na - 1)]
    comps_b = [_Component(statistics.variance(b) / nb, nb - 1)]
    if extra_se_a > 0 and extra_dof_a > 0:
        comps_a.append(_Component(extra_se_a ** 2, extra_dof_a))
    if extra_se_b > 0 and extra_dof_b > 0:
        comps_b.append(_Component(extra_se_b ** 2, extra_dof_b))

    var_mean = sum(c.var for c in comps_a) + sum(c.var for c in comps_b)
    se = math.sqrt(var_mean)
    diff = ma - mb
    if se == 0.0:
        return TTestResult(t=math.inf if diff else 0.0, dof=na + nb - 2,
                           p_value=0.0 if diff else 1.0, mean_diff=diff, std_error=0.0)
    t = diff / se
    denom = sum(c.var ** 2 / c.dof for c in comps_a + comps_b if c.dof > 0)
    dof = var_mean ** 2 / denom if denom > 0 else (na + nb - 2)
    return TTestResult(t=t, dof=dof, p_value=student_t_two_sided_p(t, dof),
                       mean_diff=diff, std_error=se)
