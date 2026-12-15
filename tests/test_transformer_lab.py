import json

import pytest

from electrolab.solver import CircuitError
from electrolab.transformer_lab import experiment

BASE = dict(model="real", mode="ratio", n1="1000", n2="100", voltage="230", rated="1",
            r1="45", x1="55", r2=".45", x2=".55", rc="46000", xm="12000", kind="R",
            R="23", X="12", pf=".8", beta="100", level="50")


def run(**changes):
    data = experiment(BASE | changes)
    json.dumps(data, allow_nan=False)
    return data


def test_ratio():
    r = run(model="ideal")
    assert r["ratioI"] == r["ratioU"] == r["a"] == 10
    assert r["reflected"] == dict(re=2300, im=0)
    assert r["signals"][1]["re"] == 23
    for p in r["samples"]:
        assert p["u2"] == pytest.approx(p["x"]/10)
        assert p["p2"] == pytest.approx(p["u2"]**2/23)


def test_open_short():
    oc = run(mode="open")
    assert oc["point"]["i2"] == 0
    sc = run(mode="short")
    assert sc["point"]["u1"] == pytest.approx(sc["limit"]/2)
    assert sc["point"]["i1"] == pytest.approx(.05)
    for p in sc["samples"]:
        assert p["u1"] <= 23 and p["u2"] == 0
        assert p["i1"] <= .100000001 and p["i2"] <= 1
        assert p["p1"] == pytest.approx(p["copper"] + p["iron"])
    assert run(mode="short", rated=100)["limit"] == 23


@pytest.mark.parametrize("kind", ["R", "RL", "RC"])
def test_characteristics(kind):
    r = run(mode="load", kind=kind)
    assert r["samples"][40] == r["point"]
    assert r["samples"][0]["i2"] == 0
    assert r["q2"] * (1 if kind == "RL" else -1) >= 0
    e = run(mode="eff", kind=kind, beta=83)
    assert e["beta"] == pytest.approx(83)
    assert len(e["samples"]) == 61
    for p in e["samples"]:
        assert p["i2"] == pytest.approx(p["x"]/100)
        assert p["p2"] == pytest.approx(p["i2"]*p["u2"]*(1 if kind == "R" else .8))
        assert p["eta"] == pytest.approx(100*p["p2"]/p["p1"])


def test_unreachable():
    r = run(mode="eff", rated=30, beta=20)
    assert r["warning"] and len(r["samples"]) < 61
    with pytest.raises(CircuitError):
        run(mode="eff", rated=30)


@pytest.mark.parametrize("bad", [dict(R=""), dict(X=-5, kind="RL"), dict(mode="short", level=101),
                                 dict(mode="short", model="ideal"), dict(mode="load", R=0),
                                 dict(mode="eff", beta=-1), dict(mode="eff", pf=2, kind="RC"),
                                 dict(n1="1.1"), dict(mode="abc"), dict(kind="C"), dict(xm="nan")])
def test_reject(bad):
    with pytest.raises(CircuitError):
        run(**bad)


def test_subnormal_rate_never_becomes_open_or_divides_by_zero():
    for beta in ("1e-313", "1e-322", "151"):
        with pytest.raises(CircuitError, match="负载率.*150%"):
            run(mode="eff", rated=1e-9, beta=beta)


def test_zero_rate_is_open_and_reactive_ideal_has_no_efficiency():
    zero = run(mode="eff", beta=0)
    assert zero["z"] is None and zero["point"]["i2"] == 0
    reactive = run(mode="eff", model="ideal", kind="RC", pf=0)
    assert reactive["point"]["eta"] is None
    assert all(p["eta"] is None for p in reactive["samples"])


def test_efficiency_load_range_and_open():
    # U20=23 V，I2N=1 A。R=1 GΩ 对应 2.3e-6%，再轻载就越界。
    with pytest.raises(CircuitError, match="负载率.*2.3e\\+12.*2.3e-06%.*0%.*空载"):
        run(mode="eff", model="ideal", beta="1e-9")
    at_limit = run(mode="eff", model="ideal", beta="2.3e-6")
    assert at_limit["z"]["re"] == pytest.approx(1e9)
    assert "2.3e-06%" in at_limit["beta_hint"]
    assert "1.15e-06%" in run(mode="eff", model="ideal", rated=2)["beta_hint"]
    assert run(mode="eff", model="ideal", beta=0)["z"] is None


@pytest.mark.parametrize("kind", ["RL", "RC"])
def test_efficiency_limits_both_impedance_components(kind):
    # cosφ=0.8，sinφ=±0.6，最大分量 0.8|Z| 确定负载率下界。
    r = run(mode="eff", model="ideal", beta="2e-6", kind=kind)
    assert "1.84e-06%" in r["beta_hint"]
    assert abs(r["z"]["im"]) == pytest.approx(6.9e8)
    assert r["z"]["re"] == pytest.approx(9.2e8)
    with pytest.raises(CircuitError, match="负载率.*调高"):
        run(mode="eff", kind=kind, beta="1e-9")


def test_efficiency_range_unreachable_or_no_positive_rate():
    with pytest.raises(CircuitError, match="负载率.*调低.*0%"):
        run(mode="eff", rated=30, beta=100)
    with pytest.raises(CircuitError, match="负载率.*没有.*额定.*0%"):
        run(mode="eff", model="ideal", rated=1e-9, beta=100)
    empty = run(mode="eff", model="ideal", rated=1e-9, beta=0)
    assert empty["z"] is None and "没有" in empty["beta_hint"]


def test_efficiency_minimum_impedance_and_partial_scan():
    # 1e-8 V、变比 10、I2N=1 A，最小允许电阻 1e-9 Ω 限定上界 100%。
    with pytest.raises(CircuitError, match="负载率.*调低.*100%"):
        run(mode="eff", model="ideal", voltage=1e-8, beta=120)
    partial = run(mode="eff", model="ideal", rated=1e-7, beta=100)
    assert partial["samples"][-1]["x"] == 150 and partial["warning"]
    assert all(p["x"] >= 23 for p in partial["samples"])
