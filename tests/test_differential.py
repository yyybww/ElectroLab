"""大共模电压下的局部压差。小量断言不使用默认绝对容差。"""
from decimal import Decimal, localcontext
from itertools import permutations

import pytest

from electrolab.ac import ACPart, solve_ac
from electrolab.bridge import evaluate
from electrolab.solver import CircuitError, Component, solve
from electrolab.sweep import sweep


def test_dc_parallel_differential():
    parts = [Component("V1", "V", "A", "0", 230),
             Component("V2", "V", "B", "A", 1e-14),
             Component("R", "R", "B", "A", 1e-9)]
    result = solve(parts)
    assert result.drops["R"] == result.drops["V2"] == pytest.approx(1e-14, abs=0, rel=1e-12)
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


CASES = [(10, 1e-16, 1), (230, 1e-14, 1), (230, 1e-12, 1), (230, 1e-9, 1),
         (230, 1e-14, 1e-3), (1e6, 1e-11, 1), (230, 1e-14, 1e-9),
         (230, 1e-14, 1e-12), (230, 1e-14, 10), (0, 1e-14, 1)]


def reference(common, delta, resistance):
    # 独立用十进制节点电位差复算，避免把同一次二进制减法当作标准。
    with localcontext() as ctx:
        ctx.prec = 80
        va = Decimal(str(common))
        vb = va + Decimal(str(delta))
        i = (vb - va) / Decimal(str(resistance))
        return float(i), float((vb - va) * i)


@pytest.mark.parametrize("common,delta,resistance", CASES)
def test_dc_order_and_polarity(common, delta, resistance):
    current, power = reference(common, delta, resistance)
    # 节点按首次出现排序。六种排列同时覆盖 A、B 两种先后顺序。
    for parts in permutations([Component("V1", "V", "A", "0", common),
                               Component("V2", "V", "B", "A", -delta),
                               Component("R", "R", "A", "B", resistance)]):
        result = solve(parts)
        assert result.currents["R"] == pytest.approx(current, rel=1e-12, abs=0)
        assert result.currents["V2"] == pytest.approx(current, rel=1e-12, abs=0)
        assert result.powers["R"] == pytest.approx(power, rel=1e-12, abs=0)
        assert result.drops["V2"] == pytest.approx(-delta, rel=1e-12, abs=0)


def test_dc_zero_requires_consistent_loop():
    # 二进制输入的精确值不满足 1 + 0.1 = 1.1，舍入后两节点恰好相等。
    with pytest.raises(CircuitError, match="精度"):
        solve([Component("V1", "V", "A", "0", 1), Component("V2", "V", "B", "A", .1),
               Component("V3", "V", "C", "0", 1.1), Component("R", "R", "B", "C", 1)])


def test_dc_two_small_sources_cannot_share_one_reference():
    with pytest.raises(CircuitError, match="V3.*压差"):
        solve([Component("V1", "V", "A", "0", 230), Component("V2", "V", "B", "A", 1e-14),
               Component("V3", "V", "C", "0", 1e-14), Component("R", "R", "B", "A", 1)])
