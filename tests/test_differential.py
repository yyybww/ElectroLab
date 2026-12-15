"""大共模电压下的局部压差。小量断言不使用默认绝对容差。"""
import pytest

from electrolab.ac import ACPart, solve_ac
from electrolab.bridge import evaluate
from electrolab.solver import Component, solve
from electrolab.sweep import sweep


def test_dc_parallel_differential():
    parts = [Component("V1", "V", "A", "0", 230),
             Component("V2", "V", "B", "A", 1e-14),
             Component("R", "R", "B", "A", 1e-9)]
    result = solve(parts)
    assert result.currents == pytest.approx({"V1": 0, "V2": -1e-5, "R": 1e-5}, abs=0, rel=1e-12)
    assert result.powers == pytest.approx({"V1": 0, "V2": -1e-19, "R": 1e-19}, abs=0, rel=1e-12)


AC_PARTS = [ACPart("V1", "AC", "A", "0", 230),
            ACPart("V2", "AC", "B", "A", 1e-14),
            ACPart("R", "R", "B", "A", 1)]


def test_ac_parallel_differential():
    result = solve_ac(AC_PARTS, 50)
    assert result.drops["V2"] == result.drops["R"] == pytest.approx(1e-14, rel=1e-12, abs=0)
    assert result.currents["R"] == pytest.approx(1e-14, rel=1e-12, abs=0)
    assert result.currents["V2"] == pytest.approx(-1e-14, rel=1e-12, abs=0)


@pytest.mark.parametrize("stop,count", [(100, 2), (100000, 121)])
def test_parallel_sweep(stop, count):
    rows = [dict(kind=p.kind, name=p.name, a=p.a, b=p.b, value=str(p.value)) for p in AC_PARTS]
    answer, parts, result = evaluate({"circuit": dict(mode="ac", frequency="50", rows=rows)})
    assert "error" not in answer and result is not None
    points = sweep(parts, "V2", ("drop", "R"), 10, stop, count)
    assert len(points) == count
    for point in points:
        assert (point.magnitude, point.db, point.phase) == pytest.approx((1, 0, 0))
