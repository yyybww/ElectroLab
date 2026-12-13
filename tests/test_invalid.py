"""非法参数和无唯一解的连接应给出明确的电路异常。"""

import pytest

from electrolab.solver import CircuitError, Component, solve


@pytest.mark.parametrize("resistance", [0, -1000, float("inf"), float("nan"), "无效"])
def test_invalid_resistance(resistance):
    with pytest.raises(CircuitError):
        solve([
            Component("V1", "V", "A", "0", 5),
            Component("R1", "R", "A", "0", resistance),
        ])


@pytest.mark.parametrize("voltage", [float("-inf"), float("nan")])
def test_non_finite_voltage(voltage):
    with pytest.raises(CircuitError):
        solve([
            Component("V1", "V", "A", "0", voltage),
            Component("R1", "R", "A", "0", 1000),
        ])


@pytest.mark.parametrize(
    "row",
    [
        ("", "R", "A", "0", 1000),
        ("R1", "R", "A", "0", 1000),
        ("R2", "R", "", "0", 1000),
        ("R2", "R", "A", " ", 1000),
        ("X1", "X", "A", "0", 1000),
    ],
    ids=["缺少名称", "重名", "缺少起点", "终点为空白", "不支持的类型"],
)
def test_invalid_component_row(row):
    with pytest.raises(CircuitError):
        solve([
            Component("V1", "V", "A", "0", 5),
            Component("R1", "R", "A", "0", 2000),
            Component(*row),
        ])


def test_empty_circuit():
    with pytest.raises(CircuitError):
        solve([])


def test_no_ground():
    with pytest.raises(CircuitError):
        solve([
            Component("V1", "V", "A", "B", 5),
            Component("R1", "R", "A", "B", 1000),
        ])


def test_floating_island_even_with_ground_elsewhere():
    """孤立支路有确定的电压差，但无法确定对地电压。"""
    with pytest.raises(CircuitError):
        solve([
            Component("V1", "V", "A", "0", 5),
            Component("R1", "R", "A", "0", 1000),
            Component("V2", "V", "B", "C", 3),
            Component("R2", "R", "B", "C", 2000),
        ])


def test_shorted_ideal_source():
    with pytest.raises(CircuitError):
        solve([
            Component("V1", "V", "A", "A", 5),
            Component("R1", "R", "A", "0", 1000),
        ])


@pytest.mark.parametrize("second_voltage", [5, 6], ids=["电流分配不唯一", "电压约束冲突"])
def test_parallel_ideal_sources(second_voltage):
    with pytest.raises(CircuitError):
        solve([
            Component("V1", "V", "A", "0", 5),
            Component("V2", "V", "A", "0", second_voltage),
            Component("R1", "R", "A", "0", 1000),
        ])


def test_dependent_ideal_source_loop():
    """即使三条边没有重复，电压源闭环也会造成电流不唯一。"""
    with pytest.raises(CircuitError):
        solve([
            Component("V1", "V", "A", "0", 12),
            Component("V2", "V", "A", "B", 7),
            Component("V3", "V", "B", "0", 5),
            Component("R1", "R", "B", "0", 1000),
        ])
