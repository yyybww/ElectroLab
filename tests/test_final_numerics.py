"""第四轮验收反例及其物理对照。"""
import math

import pytest

from electrolab.ac import ACPart as A, solve_ac
from electrolab.ac_circuits import signals
from electrolab.solver import CircuitError, Component, solve
from electrolab.sweep import sweep
from electrolab.ui import ac_results


def split(ac, trigger, resistance=64):
    part, kind = (A, "AC") if ac else (Component, "V")
    return [part("V1", kind, "A", "0", 1024), part("V2", kind, "B", "A", trigger),
            part("V3", kind, "C", "0", 256), part("V4", kind, "D", "C", 2**-43),
            part("R1", "R", "D", "M", resistance), part("R2", "R", "M", "C", resistance)]


@pytest.mark.parametrize("ac", [False, True])
def test_reference_must_preserve_other_series_divider(ac):
    run = (lambda ps: solve_ac(ps, 73)) if ac else solve
    control = run(split(ac, 0))
    for name in ("R1", "R2"):
        assert control.drops[name] == 2**-44
        assert control.currents[name] == 2**-50
        assert control.powers[name] == 2**-94
    with pytest.raises(CircuitError, match="精度"):
        run(split(ac, 1e-15))


def test_split_sweep():
    for name in ("R1", "R2"):
        with pytest.raises(CircuitError, match="10 Hz.*参考源 V4.*精度"):
            sweep(split(True, 1e-15), "V4", ("drop", name), 10, 1e5, 121)


def test_large_load_cannot_mask_local_imbalance():
    with pytest.raises(CircuitError, match="精度|守恒"):
        solve([*split(False, 1e-15, 2**-24), Component("load", "R", "A", "0", .25)])


def render(monkeypatch, parts, result):
    html = []
    monkeypatch.setattr(ac_results.st, "html", html.append)
    ac_results.show_ac(parts, result)
    return "".join(html)


def test_internal_lc_cancellation(monkeypatch):
    f = 2250.7907903927653
    parts = [A("U", "AC", "S", "0", 12), A("Ra", "R", "S", "X", 1),
             A("L1", "L", "X", "Y", .001), A("C1", "C", "X", "Y", 5*1e-6),
             A("Rb", "R", "Y", "0", 1)]
    r = solve_ac(parts, f)
    assert r.uncertain_source == "U" and not r.open_branches
    html = render(monkeypatch, parts, r)
    assert "精度不足" in html and "Z = U" not in html and "守恒校验通过" not in html
    assert not any(s["name"] == "电流 · Ra" for s in signals(r))
    for target in [("current", "U"), ("current", "Rb"), ("drop", "Ra"), ("node", "Y")]:
        with pytest.raises(CircuitError, match="Hz.*参考源 U.*精度不足"):
            sweep(parts, "U", target, f, 2*f, 2)
    for frequency in (f*.99, f*1.01):
        r = solve_ac(parts, frequency)
        w = math.tau * frequency
        assert r.uncertain_source is None
        assert -12/r.currents["U"] == pytest.approx(2 - 1j/(w*5e-6 - 1/(w*.001)))


def test_pure_inductor_phase(monkeypatch):
    parts = [A("U", "AC", "P", "0", 10, 30), A("L", "L", "P", "0", .02)]
    r = solve_ac(parts, 60)
    assert -r.drops["U"]/r.currents["U"] == pytest.approx(1j*math.tau*60*.02)
    html = render(monkeypatch, parts, r)
    assert "Z = U" in html and "精度不足" not in html and "0 +7.5398j" in html


def test_equivalent_turns_and_real_phase_difference():
    for phase in (360, -720, 360000000, -360000000, 1e-8):
        parts = [A("U1", "AC", "P", "0", 10), A("U2", "AC", "Q", "0", 10, phase),
                 A("R", "R", "P", "Q", 1e-6)]
        r = solve_ac(parts, 60)
        expected = -1j * 1e7 * math.sin(math.radians(phase)) if phase == 1e-8 else 0
        assert r.currents["R"] == pytest.approx(expected, rel=1e-12, abs=0)
        assert r.powers["R"] == pytest.approx(abs(expected)**2 * 1e-6, rel=1e-12, abs=0)
        for p in sweep(parts, "U2", ("current", "R"), 50, 100, 3):
            assert p.magnitude == pytest.approx(abs(expected)/10, rel=1e-12, abs=0)
            if not expected:
                assert p.phase is p.db is None
