"""用手算结果和电路定律交叉验证直流求解器，数值采用 V、A、Ω、W。"""

from math import fsum

import pytest

from electrolab.solver import Component, solve


def check_laws(parts, result):
    """按元件表的参考方向，逐个检查节点电流、元件功率和全电路功率。"""
    nodes = {node for part in parts for node in (part.a, part.b)}
    names = {part.name for part in parts}
    assert set(result.voltages) == nodes
    assert set(result.currents) == set(result.powers) == names
    assert result.voltages["0"] == 0
    outgoing = {node: [] for node in nodes}
    for part in parts:
        current = result.currents[part.name]
        drop = result.voltages[part.a] - result.voltages[part.b]
        outgoing[part.a].append(current)
        outgoing[part.b].append(-current)
        if part.kind == "R":
            assert current == pytest.approx(drop / part.value)
            assert result.powers[part.name] >= 0
        else:
            assert drop == pytest.approx(part.value)
        assert result.powers[part.name] == pytest.approx(drop * current)

    for node, currents in outgoing.items():
        assert fsum(currents) == pytest.approx(0, abs=1e-12), f"节点 {node} 不满足 KCL"
    assert fsum(result.powers.values()) == pytest.approx(0, abs=1e-12)


@pytest.mark.parametrize("voltage", [10, -10, 0])
def test_ohms_law_and_polarity(voltage):
    """翻转电源极性时，电流反向，电阻仍然消耗功率。"""
    parts = [
        Component("V1", "V", "A", "0", voltage),
        Component("R1", "R", "A", "0", 2000),
    ]
    result = solve(parts)
    assert result.currents["R1"] == pytest.approx(voltage / 2000)
    assert result.powers["R1"] == pytest.approx(voltage**2 / 2000)
    check_laws(parts, result)


def test_series_voltage_divider():
    parts = [
        Component("V1", "V", "A", "0", 12),
        Component("R1", "R", "A", "B", 1000),
        Component("R2", "R", "B", "0", 2000),
    ]
    result = solve(parts)
    assert result.voltages["B"] == pytest.approx(8)
    i = result.currents
    assert i["R1"] == pytest.approx(0.004)
    assert i["R2"] == pytest.approx(i["R1"])
    # KVL 用电流和阻值还原压降，避免直接相减节点电压而恒为零。
    assert i["R1"] * 1000 + i["R2"] * 2000 == pytest.approx(12)
    check_laws(parts, result)


def test_parallel_branches_with_opposite_reference_directions():
    parts = [
        Component("R1", "R", "A", "0", 1000),
        Component("R2", "R", "0", "A", 3000),
        Component("V1", "V", "A", "0", 9),
    ]
    result = solve(parts)
    assert result.currents == pytest.approx({"V1": -0.012, "R1": 0.009, "R2": -0.003})
    check_laws(parts, result)


def test_series_parallel():
    """1 kΩ 串联一个等效为 1 kΩ 的并联网络。"""
    parts = [
        Component("V1", "V", "A", "0", 12),
        Component("R1", "R", "A", "B", 1000),
        Component("R2", "R", "B", "0", 1500),
        Component("R3", "R", "B", "0", 3000),
    ]
    result = solve(parts)
    assert result.voltages["B"] == pytest.approx(6)
    assert result.currents == pytest.approx(
        {"V1": -0.006, "R1": 0.006, "R2": 0.004, "R3": 0.002}
    )
    check_laws(parts, result)


def test_unbalanced_bridge():
    """非平衡电桥不能直接做串并联化简，跨接电阻应有 1 mA 电流。"""
    parts = [
        Component("V1", "V", "A", "0", 7),
        Component("R1", "R", "A", "L", 1000),
        Component("R2", "R", "L", "0", 2000),
        Component("R3", "R", "A", "B", 2000),
        Component("R4", "R", "B", "0", 1000),
        Component("R5", "R", "L", "B", 1000),
    ]
    result = solve(parts)
    assert result.voltages == pytest.approx({"0": 0, "A": 7, "L": 4, "B": 3})
    i = result.currents
    assert i["R5"] == pytest.approx(0.001)
    assert i["V1"] == pytest.approx(-0.005)
    assert 1000 * i["R1"] + 1000 * i["R5"] - 2000 * i["R3"] == pytest.approx(0)
    check_laws(parts, result)


def test_voltage_source_between_non_ground_nodes_absorbs_power():
    """V2 的两端均不接地，电流流入正端，此时 V2 吸收功率。"""
    parts = [
        Component("V1", "V", "A", "0", 12),
        Component("V2", "V", "A", "B", 7),
        Component("R1", "R", "B", "0", 1000),
    ]
    result = solve(parts)
    assert result.voltages["B"] == pytest.approx(5)
    assert result.powers == pytest.approx({"V1": -0.060, "V2": 0.035, "R1": 0.025})
    check_laws(parts, result)
