"""开路、等电位和真实微小电流的回归测试。"""

import pytest

from electrolab.solver import CircuitError, Component, solve


@pytest.mark.parametrize("r1,r2", [(1, 1000), (1000, 1), (220, 4700), (.1, 22000), (1e6, .001)])
def test_open_branch(r1, r2):
    result = solve([
        Component("V", "V", "A", "0", 12),
        Component("R1", "R", "A", "B", r1),
        Component("R2", "R", "B", "C", r2),
    ])
    assert result.voltages == pytest.approx({"0": 0, "A": 12, "B": 12, "C": 12})
    assert all(i == 0 for i in result.currents.values())


@pytest.mark.parametrize("upper,lower", [(330, 330), (220, 2200), (330, 10)])
def test_balanced_bridge(upper, lower):
    parts = [Component("V", "V", "A", "0", 12),
             Component("R1", "R", "A", "B", upper),
             Component("R2", "R", "B", "0", lower),
             Component("R3", "R", "A", "C", upper),
             Component("R4", "R", "C", "0", lower),
             Component("R5", "R", "B", "C", 1000)]
    result = solve(parts)
    assert result.voltages["B"] == result.voltages["C"] == pytest.approx(12 * lower / (upper + lower))
    assert result.currents["R5"] == result.powers["R5"] == 0


def test_tiny_current_is_preserved():
    result = solve([Component("V", "V", "A", "0", 1),
                    Component("R1", "R", "A", "0", 1000),
                    Component("R2", "R", "A", "0", 1e15)])
    assert result.currents["R2"] == pytest.approx(1e-15, rel=1e-12, abs=0)


def test_resistor_only():
    result = solve([Component("R", "R", "1", "0", 3.3)])
    assert result.voltages == {"0": 0.0, "1": 0.0}
    assert result.currents["R"] == 0


def test_numeric_overflow_rejected():
    with pytest.raises(CircuitError):
        solve([Component("V", "V", "1", "0", 1e300),
               Component("R", "R", "1", "0", 1)])
