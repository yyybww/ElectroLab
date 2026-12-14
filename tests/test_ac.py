"""独立解析解、守恒和故障检查。"""
import cmath
import math

import pytest

from electrolab.ac import ACPart as P, angle, solve_ac
from electrolab.solver import CircuitError

F = 1000 / math.tau  # ω = 1000 rad/s
V = P("U", "AC", "A", "0", 10)


@pytest.mark.parametrize("kind,value,z,current,s,pf", [
    ("R", 100, 100, .1, 1, 1),
    ("C", 1e-5, -100j, .1j, -1j, 0),
    ("L", .1, 100j, -.1j, 1j, 0),
])
def test_pure_load(kind, value, z, current, s, pf):
    r = solve_ac([V, P("X", kind, "A", "0", value)], F)
    assert r.impedances["X"] == pytest.approx(z)
    assert r.currents["X"] == pytest.approx(current)
    assert r.powers == pytest.approx({"X": s, "U": -s})
    assert r.power_factor("X") == pytest.approx(pf)
    assert abs(r.powers["X"]) == pytest.approx(1)


def test_series_resonance():
    parts = [V, P("R", "R", "A", "B", 20), P("L", "L", "B", "C", .1),
             P("C", "C", "C", "0", 10e-6)]
    f0 = 1 / (math.tau * math.sqrt(.1 * 10e-6))
    for ratio in (.5, 1, 2):
        r = solve_ac(parts, f0 * ratio)
        expected = 10 / (20 + 100j * (ratio - 1/ratio))
        assert r.currents["R"] == pytest.approx(expected)
        assert sum(r.drops[k] for k in "RLC") == pytest.approx(10)
        assert r.kcl_error < 1e-12 and r.power_error < 1e-12
        assert r.power_factor("U") == pytest.approx(20 * abs(expected) / 10)


def test_parallel_and_mixed():
    branches = [P("R", "R", "A", "0", 50), P("C", "C", "A", "0", 1e-5),
                P("L", "L", "A", "0", .1)]
    r = solve_ac([V, *branches], F)
    assert r.currents["U"] == pytest.approx(-.2)
    r = solve_ac([P("U", "AC", "B", "0", 10, 90), P("Rs", "R", "B", "A", 50),
                  *branches], F)
    assert r.voltages["A"] == pytest.approx(5j)
    assert r.currents["Rs"] == pytest.approx(.1j)
    assert angle(r.voltages["B"]) == pytest.approx(90)
    assert sum(r.powers.values()) == pytest.approx(0)


def test_two_phases():
    r = solve_ac([V, P("E", "AC", "B", "0", 10, -90), P("R", "R", "A", "B", 10)], F)
    assert r.currents["R"] == pytest.approx(1+1j)
    assert r.powers["R"] == pytest.approx(20)
    assert angle(0j) is None


@pytest.mark.parametrize("p,f,msg", [
    (P("C", "C", "A", "0", 0), F, "参数"),
    (P("L", "L", "A", "0", -1), F, "参数"),
    (P("R", "R", "A", "0", math.nan), F, "参数"),
    (P("E", "AC", "B", "0", 1, math.inf), F, "初相"),
    (P("L", "L", "B", "C", .1), F, "悬浮"),
    (P("E", "AC", "A", "0", 4), F, "奇异"),
    (P("E", "AC", "A", "0", 10), F, "奇异"),
    (V, 0, "频率"), (V, math.inf, "频率"),
])
def test_invalid(p, f, msg):
    with pytest.raises(CircuitError, match=msg):
        solve_ac([V, p], f)
