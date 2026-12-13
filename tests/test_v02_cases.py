"""使用独立预期值验证新版教学案例，覆盖故障与开路。"""

import pytest

from electrolab.circuits import CASES
from electrolab.solver import CircuitError, solve


def test_wheatstone():
    result = solve(CASES["惠斯通电桥（平衡）"])
    assert result.voltages["B"] == result.voltages["C"] == 5
    assert result.currents["R5"] == 0
    assert result.currents["V1"] == pytest.approx(-.0075)


def test_two_sources():
    result = solve(CASES["双电源供电"])
    assert result.voltages["B"] == 4.5
    assert result.currents == pytest.approx(
        {"V1": -.0075, "V2": -.0015, "R1": .0075, "R2": .0015, "R3": .009})
    assert result.powers["V1"] == pytest.approx(-.09)
    assert result.powers["V2"] == pytest.approx(-.009)


def test_open_circuit():
    result = solve(CASES["开路支路"])
    assert result.voltages["B"] == 9
    assert not any(result.currents.values())


@pytest.mark.parametrize("title,error", [
    ("悬浮节点", "悬浮"), ("电源短路", "短路"), ("电源冲突", "约束冲突"),
])
def test_fault(title, error):
    with pytest.raises(CircuitError, match=error):
        solve(CASES["故障 · " + title])
