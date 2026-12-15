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


@pytest.mark.parametrize("common,delta,resistance", CASES)
def test_ac_order_and_phase(common, delta, resistance):
    current, power = reference(common, delta, resistance)
    # +60° 的单位相量，用解析实、虚部验证。电阻方向与电源相反。
    unit = complex(.5, 3**.5 / 2)
    for parts in permutations([ACPart("V1", "AC", "A", "0", common, 23),
                               ACPart("V2", "AC", "B", "A", delta, 60),
                               ACPart("R", "R", "A", "B", resistance)]):
        result = solve_ac(parts, 50)
        assert result.drops["V2"] == pytest.approx(delta * unit, rel=1e-12, abs=0)
        assert result.drops["R"] == pytest.approx(-delta * unit, rel=1e-12, abs=0)
        assert result.currents["R"] == pytest.approx(-current * unit, rel=1e-12, abs=0)
        assert result.currents["V2"] == pytest.approx(-current * unit, rel=1e-12, abs=0)
        assert result.powers["R"] == pytest.approx(power, rel=1e-12, abs=0)


def test_local_divider_output_is_recomputed():
    # 输出端没有并联源。只替换分母或并联电阻压降仍会把分压读成零。
    load = [ACPart("R1", "R", "B", "M", 1), ACPart("R2", "R", "M", "A", 3)]
    parts = [*AC_PARTS[:2], *load]
    points = sweep(parts, "V2", ("drop", "R2"), 10, 1000, 3)
    for point in points:
        assert point.magnitude == pytest.approx(.75)
        assert point.phase == pytest.approx(0)
    dc = [Component(p.name, "V" if p.kind == "AC" else "R", p.a, p.b, p.value) for p in parts]
    result = solve(dc)
    assert result.drops["R2"] == pytest.approx(7.5e-15, rel=1e-12, abs=0)
    assert result.currents["R2"] == pytest.approx(2.5e-15, rel=1e-12, abs=0)


def test_ac_non_reference_source_must_also_be_resolved():
    parts = [*AC_PARTS, ACPart("V3", "AC", "C", "0", 1e-14)]
    with pytest.raises(CircuitError, match="V3.*压差"):
        solve_ac(parts, 50)
    with pytest.raises(CircuitError, match="10 Hz.*参考源 V2.*V3.*压差"):
        sweep(parts, "V2", ("drop", "R"), 10, 1000, 3)
    rows = [dict(kind=p.kind, name=p.name, a=p.a, b=p.b, value=str(p.value)) for p in parts]
    answer, _, result = evaluate({"circuit": dict(mode="ac", frequency="50", rows=rows)})
    assert result is None and "V3" in answer["error"]


def test_ac_checks_phase_even_when_magnitude_is_correct(monkeypatch):
    import numpy as np

    original = np.linalg.solve

    def rotate_second_source(matrix, rhs):
        x = original(matrix, rhs)
        x[1] *= 1j
        return x

    monkeypatch.setattr(np.linalg, "solve", rotate_second_source)
    with pytest.raises(CircuitError, match="V2.*约束"):
        solve_ac([AC_PARTS[0], ACPart("V2", "AC", "B", "0", 1e-14)], 50)


@pytest.mark.parametrize("bad,reason", [(0j, "为零"), (1e-14j, "相量不符"),
                                        (2e-14, "相量不符"), (complex("nan"), "有限"),
                                        (complex("inf"), "有限"), (None, "缺失")])
def test_sweep_checks_every_reference(monkeypatch, bad, reason):
    seen = []

    def unreliable(parts, frequency):
        result = solve_ac(parts, frequency)
        seen.append(frequency)
        if len(seen) == 2:
            if bad is None:
                del result.drops["V2"]
            else:
                result.drops["V2"] = bad
        return result

    monkeypatch.setattr("electrolab.sweep.solve_ac", unreliable)
    with pytest.raises(CircuitError, match=f"100 Hz.*参考源 V2.*{reason}"):
        sweep(AC_PARTS, "V2", ("drop", "R"), 10, 1000, 3)
    assert seen == pytest.approx([10, 100])


def test_sweep_rejects_zero_reference_setting():
    with pytest.raises(CircuitError, match="10 Hz.*参考源 V0.*为零"):
        sweep([ACPart("V0", "AC", "A", "0", 0)], "V0", ("node", "A"), 10, 100, 2)


def test_retry_must_not_erase_another_output():
    # 原参考点下 C ≈ 2.3e−16 V，改用 A 后它和原地节点都舍入为 −230 V。
    parts = [*AC_PARTS, ACPart("R1", "R", "A", "C", 1e18), ACPart("R2", "R", "C", "0", 1)]
    dc = [Component(p.name, "V" if p.kind == "AC" else "R", p.a, p.b, p.value) for p in parts]
    with pytest.raises(CircuitError, match="节点 C.*精度"):
        solve(dc)
    with pytest.raises(CircuitError, match="10 Hz.*参考源 V2.*节点 C.*精度"):
        sweep(parts, "V2", ("node", "C"), 10, 100, 2)
