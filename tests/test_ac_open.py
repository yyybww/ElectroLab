"""交流开路、端口相量可信度与高阻负载。"""
import math

import pytest

from electrolab.ac import ACPart as P, angle, solve_ac
from electrolab.ac_circuits import signals
from electrolab.solver import CircuitError
from electrolab.sweep import sweep
from electrolab.ui import ac_results


V = P("AC1", "AC", "A", "0", 10)


def render(monkeypatch, parts, result):
    html = []
    monkeypatch.setattr(ac_results.st, "html", html.append)
    ac_results.show_ac(parts, result)
    return "".join(html)


@pytest.mark.parametrize("kind,value", [("R", 1000), ("L", .01), ("C", 1e-6)])
def test_open_chain(monkeypatch, kind, value):
    parts = [V, P("R1", "R", "A", "B", 1000), P("X", kind, "B", "C", value)]
    r = solve_ac(parts, 50)
    assert all(i == 0 and angle(i) is None for i in r.currents.values())
    assert all(s == 0 for s in r.powers.values())
    assert r.voltages["A"] == r.voltages["B"] == r.voltages["C"] == 10
    html = render(monkeypatch, parts, r)
    assert "开路" in html and "Z = U" not in html and "0 A ∠ —" in html
    assert all(p.phase is None and p.magnitude == 0
               for p in sweep(parts, "AC1", ("current", "X"), 10, 1000, 3))


def test_high_resistance_with_open_tail(monkeypatch):
    parts = [V, P("R", "R", "A", "0", 1e16), P("L", "L", "A", "B", .01),
             P("C", "C", "B", "C", 1e-6)]
    r = solve_ac(parts, 50)
    assert r.currents["L"] == r.currents["C"] == 0
    assert r.currents["AC1"] == pytest.approx(-1e-15, rel=1e-12, abs=0)
    assert "1e+16 Ω" in render(monkeypatch, parts, r)


def test_parallel_cancellation_is_not_a_topological_open(monkeypatch):
    parts = [V, P("L", "L", "A", "0", .01), P("C", "C", "A", "0", 1e-6)]
    f = 1 / (math.tau * math.sqrt(.01 * 1e-6))
    r = solve_ac(parts, f)
    html = render(monkeypatch, parts, r)
    assert "精度不足" in html and "Z = U" not in html and "开路" not in html
    assert abs(r.currents["L"]) == pytest.approx(.1)
    assert not any(s["name"] == "电流 · AC1" for s in signals(r))
    with pytest.raises(CircuitError, match="精度不足"):
        sweep(parts, "AC1", ("current", "AC1"), f, 2*f, 2)
    loaded = [*parts, P("R", "R", "A", "0", 1000)]
    loaded_result = solve_ac(loaded, f)
    assert -loaded_result.currents["AC1"] == pytest.approx(.01)
    assert "Z = U" in render(monkeypatch, loaded, loaded_result)
