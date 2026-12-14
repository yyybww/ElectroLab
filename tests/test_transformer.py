"""独立理论基准。实际模型直接在原、副边写回路方程，不折算负载或调用交流求解器。"""
import math

import numpy as np
import pytest

from electrolab.solver import CircuitError
from electrolab.transformer import Transformer, solve_transformer


def test_acceptance():
    r = solve_transformer(Transformer(ideal=True), 23)
    assert (r.u2, r.i2, r.i1, r.s2, r.s1) == pytest.approx((23, 1, .1, 23, 23))
    assert r.voltage_ratio == r.current_ratio == 10
    assert r.load_primary == 2300
    assert r.efficiency == 1 and r.regulation == r.copper == r.iron == 0


@pytest.mark.parametrize("load", [5+8j, 2-7j, 3j, -11j, 13])
@pytest.mark.parametrize("turns", [(300, 117), (15, 73), (200, 200)])
def test_ideal(turns, load):
    t = Transformer(*turns, ideal=True)
    r = solve_transformer(t, load)
    assert r.u2 * t.n1 == pytest.approx(t.voltage * t.n2)
    assert r.i1 * t.n1 == pytest.approx(r.i2 * t.n2)
    assert r.i2 == pytest.approx(r.u2 / load)
    assert t.voltage / r.i1 == pytest.approx(load * (turns[0]/turns[1])**2)
    assert r.s1 == pytest.approx(r.s2)
    assert r.efficiency == (1 if load.real else None)


def theory(t, u, z):
    # 未知数 I₁、I₂、励磁支路电流 I₀。KVL 两式及理想铁芯安匝平衡。
    zm = t.rc * 1j * t.xm / (t.rc + 1j * t.xm)
    i1, i2, i0 = np.linalg.solve([
        [t.r1 + 1j*t.x1, 0, zm],
        [0, t.r2 + 1j*t.x2 + z, -zm*t.n2/t.n1],
        [t.n1, -t.n2, -t.n1],
    ], [u, 0, 0])
    return i1, i2, i0, i0 * zm


@pytest.mark.parametrize("t", [Transformer(), Transformer(125, 250, 48, 2, False, .3, .5, 1.8, 2, 7000, 2000),
                               Transformer(x1=0, x2=0)])
@pytest.mark.parametrize("load", [23, 12+16j, 4-27j, 5j, -7j, 3-.55j, 0])
def test_real(t, load):
    u = t.voltage if load else t.short_limit
    r = solve_transformer(t, load, voltage=u)
    i1, i2, im, e = theory(t, u, load)
    assert (r.i1, r.i2, r.im, r.e1, r.u2) == pytest.approx((i1, i2, im, e, i2*load), rel=1e-10)
    pin, pout = u * i1.real, abs(i2)**2 * load.real
    assert r.s1.real == pytest.approx(pin)
    assert r.s2 == pytest.approx(load * abs(i2)**2)
    assert r.copper == pytest.approx(abs(i1)**2*t.r1 + abs(i2)**2*t.r2)
    assert r.iron == pytest.approx(abs(e)**2/t.rc)
    assert pin == pytest.approx(pout + r.copper + r.iron)
    assert r.efficiency == pytest.approx(pout/pin)
    assert r.balance < 1e-10
    if load:
        u20 = abs(solve_transformer(t, None).u2)
        assert r.regulation == pytest.approx(u20/abs(i2*load)-1)
    else:
        assert r.regulation is r.voltage_ratio is None
        assert u <= .1*t.voltage
        assert max(abs(i1)*t.n1/t.n2, abs(i2)) <= t.rated_current*(1+1e-10)


def test_open_and_leading():
    ideal = solve_transformer(Transformer(ideal=True), None)
    assert ideal.u2 == 23 and ideal.i1 == ideal.i2 == 0
    assert ideal.current_ratio is ideal.efficiency is None
    r = solve_transformer(Transformer(), None)
    assert r.i1 == pytest.approx(230/(45+55j + 1/(1/46000 + 1/12000j)))
    assert r.i2 == r.regulation == 0
    assert r.s1.real == pytest.approx(r.iron + r.copper)
    assert solve_transformer(Transformer(), 1-23j).regulation < 0


@pytest.mark.parametrize("params", [dict(n1=0), dict(n2=3.4), dict(n1=True), dict(rc=math.inf),
                                    dict(r1=0), dict(r2=-1), dict(xm=0), dict(x2=-.1),
                                    dict(voltage=math.nan), dict(rated_current=0), dict(n1=10**400)])
def test_invalid_parameters(params):
    with pytest.raises(CircuitError):
        Transformer(**params)


@pytest.mark.parametrize("z", [-1, math.inf, math.nan, True, "23", 1e-100, 1e300, complex(0, math.nan)])
def test_invalid_load(z):
    with pytest.raises(CircuitError):
        solve_transformer(Transformer(), z)


def test_short_and_bad_scaling():
    for t in [Transformer(ideal=True), Transformer(), Transformer(rated_current=1000)]:
        with pytest.raises(CircuitError, match="短路"):
            solve_transformer(t, 0)
    with pytest.raises(CircuitError):
        solve_transformer(Transformer(n1=1, n2=1000000, r2=1e-9), 1e-9)


def test_seeded_mesh_comparison():
    from random import Random

    rng = Random(401)
    for _ in range(1000):
        t = Transformer(rng.randint(50, 2000), rng.randint(50, 2000),
                        rng.uniform(10, 400), rng.uniform(.1, 20), False,
                        *(10**rng.uniform(-2, 1) for _ in range(4)),
                        10**rng.uniform(3, 6), 10**rng.uniform(2, 5))
        z = complex(rng.uniform(0, 100), rng.uniform(-100, 100))
        r = solve_transformer(t, z)
        ref = theory(t, t.voltage, z)
        for actual, expected in zip((r.i1, r.i2, r.im, r.e1), ref):
            assert abs(actual - expected) <= 1e-9 * abs(expected)
