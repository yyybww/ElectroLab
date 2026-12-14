import math

import pytest

from electrolab.ac_circuits import AC_CASES, ac_parts
from electrolab.solver import CircuitError
from electrolab.sweep import sweep


@pytest.mark.parametrize("title,tau,phase", [
    ("RC 低通滤波", 1000 * 1e-7, -45),
    ("RL 高通滤波", .1 / 1000, 45),
])
def test_cutoff(title, tau, phase):
    f = 1 / (math.tau*tau)
    parts = ac_parts(AC_CASES[title])
    points = sweep(parts, "AC1", ("node", "B"), f/10, f*10, 21)
    assert points[10].frequency == pytest.approx(f)
    assert points[10].magnitude == pytest.approx(math.sqrt(.5))
    assert points[10].db == pytest.approx(-3.01029995664)
    assert points[10].phase == pytest.approx(phase)


@pytest.mark.parametrize("title,expected,extreme", [
    ("RLC 串联谐振", .05, max), ("RLC 并联谐振", .001, min),
])
def test_resonance(title, expected, extreme):
    f0 = 1 / (math.tau * math.sqrt(.01 * 1e-6))
    parts = ac_parts(AC_CASES[title])
    points = sweep(parts, "AC1", ("current", "AC1"), f0/10, f0*10, 41)
    peak = extreme(points, key=lambda p:p.magnitude)
    assert peak.frequency == pytest.approx(f0)
    assert peak.magnitude == pytest.approx(expected)


def test_invalid_sweep():
    parts = ac_parts(AC_CASES["纯电阻交流"])
    for start, stop, size in [(10, 1, 50), (0, 1, 10), (1, 100, 1)]:
        with pytest.raises(CircuitError):
            sweep(parts, "AC1", ("drop", "R1"), start, stop, size)
