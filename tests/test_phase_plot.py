"""按实际 Plotly 数据检查相位跨界，独立复算串联 RLC 源支路响应。"""
import cmath
import math

import pytest

from electrolab.ac_circuits import AC_CASES, ac_parts
from electrolab.sweep import Response, sweep
from electrolab.ui.response import response_chart


def test_rlc_plot_preserves_every_point_and_breaks_at_wrap():
    parts = ac_parts(AC_CASES["RLC 串联谐振"])
    points = sweep(parts, "AC1", ("current", "AC1"), 10, 100000, 121)
    for p in points:
        omega = math.tau*p.frequency
        expected = -1 / (20 + 1j*(omega*.01 - 1/(omega*1e-6)))
        assert cmath.rect(p.magnitude, math.radians(p.phase)) == pytest.approx(expected, rel=1e-10)
    a, b = [(a,b) for a,b in zip(points, points[1:]) if abs(a.phase-b.phase)>180][0]
    assert (a.phase, b.phase) == pytest.approx((-177.6001267, 144.0107761))
    db, principal = response_chart(points, "A/V").data
    assert list(db.y) == [p.db for p in points]
    i = list(principal.x).index(a.frequency)
    assert list(principal.y[i:i+3]) == [a.phase, None, b.phase]
    assert not principal.connectgaps
    assert [(x,y,v) for x,y,v in zip(principal.x, principal.y, principal.customdata) if y is not None] == [
        (p.frequency, p.phase, p.magnitude) for p in points]
    continuous = response_chart(points, "A/V", unwrap=True).data[1]
    assert continuous.y[i+1] == pytest.approx(b.phase - 360)
    assert continuous.y[i+1] - continuous.y[i] == pytest.approx(-38.3890972)
    assert all(abs(x-y)<180 for x,y in zip(continuous.y, continuous.y[1:]))
    assert "主值" in principal.name and "展开" in continuous.name


def test_plot_resets_on_missing_phase_zero_and_ambiguous_half_turn():
    points = [Response(i+1, 0 if i==3 else 1, None if i==3 else 0, phase)
              for i,phase in enumerate([170, -175, -170, 90, -20, None, 0, 180, 175])]
    raw = response_chart(points, "V/V").data[1]
    assert list(raw.y) == [170, None, -175, -170, None, -20, None, 0, None, 180, 175]
    unwrapped = response_chart(points, "V/V", unwrap=True).data[1]
    assert list(unwrapped.y) == [170, 185, 190, None, -20, None, 0, None, 180, 175]
    sparse = response_chart(points[:2], "V/V", unwrap=True).data[1]
    assert list(sparse.y) == [170, None, -175]
