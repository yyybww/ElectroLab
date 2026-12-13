"""直流改进节点分析法（MNA）。使用 V、A、Ω、W，独立于界面。"""

from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal, localcontext
from math import fsum, isclose, isfinite
from numbers import Real
from typing import Iterable

import numpy as np


class CircuitError(ValueError):
    """可直接展示给学习者的电路错误。"""


@dataclass(frozen=True)
class Component:
    """电压为 Va - Vb，电流从 a 指向 b，正功率表示吸收。"""

    name: str
    kind: str  # R 电阻，V 理想独立电压源
    a: str
    b: str
    value: float


@dataclass(frozen=True)
class Solution:
    voltages: dict[str, float]
    currents: dict[str, float]
    powers: dict[str, float]
    kcl_error: float       # 最大节点电流残差，A
    power_error: float     # 功率代数和的绝对值，W


def _check_components(parts: list[Component]) -> list[str]:
    if not parts:
        raise CircuitError("元件表为空，请至少添加一个元件，并接入地节点 0。")
    names = set()
    edges = defaultdict(list)
    for i, p in enumerate(parts, 1):
        if not isinstance(p, Component):
            raise CircuitError(f"第 {i} 行的元件格式有误。")
        for label, text in (("元件名", p.name), ("起点", p.a), ("终点", p.b)):
            if not isinstance(text, str) or not text.strip() or text.strip() != text:
                raise CircuitError(f"第 {i} 行的{label}不能为空或带有首尾空格。")
        if p.name in names:
            raise CircuitError(f"元件名 {p.name} 重复，请为每个元件设置不同的名字。")
        names.add(p.name)
        if p.kind not in ("V", "R"):
            raise CircuitError(f"{p.name} 类型无效，目前只支持电阻和直流电压源。")
        if isinstance(p.value, bool) or not isinstance(p.value, Real) or not isfinite(p.value):
            raise CircuitError(f"{p.name} 的数值无效，请输入有限实数。")
        if p.kind == "R" and p.value <= 0:
            raise CircuitError(f"{p.name} 的阻值必须大于 0 Ω。零电阻代表短路，导线请用同名节点表示。")
        if p.a == p.b:
            raise CircuitError(f"{p.name} 两端都接到节点 {p.a}，形成短路。请更改接线或移除该元件。")
        edges[p.a].append(p.b)
        edges[p.b].append(p.a)

    if "0" not in edges:
        raise CircuitError("缺少参考地，所有节点悬浮。请将一个节点命名为 0。")
    reached = {"0"}
    todo = ["0"]
    while todo:
        for other in edges[todo.pop()]:
            if other not in reached:
                reached.add(other)
                todo.append(other)
    floating = edges.keys() - reached
    if floating:
        raise CircuitError(f"存在悬浮节点 {'、'.join(sorted(floating))}。请让这部分电路与节点 0 连通。")
    return [node for node in edges if node != "0"]


def _check_sources(sources: list[Component]) -> None:
    """电压源单独构成环时，约束要么矛盾，要么多余，电流均无唯一解。"""
    graph = defaultdict(list)
    for v in sources:
        graph[v.a].append((v.b, -float(v.value), v.name))
        graph[v.b].append((v.a, float(v.value), v.name))

    potential = {}
    seen_edges = set()
    for start in graph:
        if start in potential:
            continue
        potential[start] = 0.0
        todo = [start]
        while todo:
            node = todo.pop()
            for other, delta, name in graph[node]:
                if name in seen_edges:
                    continue
                seen_edges.add(name)
                target = potential[node] + delta
                if other in potential:
                    if not isclose(target, potential[other], rel_tol=1e-12, abs_tol=1e-14):
                        raise CircuitError(f"{name} 所在回路的电压源约束冲突，请检查电压、极性或短路接线。")
                    raise CircuitError(f"{name} 与其他理想电压源形成回路，电流没有唯一解。请移除重复约束或串入电阻。")
                potential[other] = target
                todo.append(other)


def _assemble(parts, nodes, sources):
    """按元件盖章，前 n 行写 KCL，后 m 行写电源两端电压约束。"""
    n = len(nodes)
    size = n + len(sources)
    index = {node: i for i, node in enumerate(nodes)}
    matrix = np.zeros((size, size))
    rhs = np.zeros(size)
    for p in parts:
        if p.kind != "R":
            continue
        g = 1.0 / float(p.value)
        a, b = index.get(p.a), index.get(p.b)
        if a is not None:
            matrix[a, a] += g
        if b is not None:
            matrix[b, b] += g
        if a is not None and b is not None:
            matrix[a, b] -= g
            matrix[b, a] -= g

    for k, v in enumerate(sources, n):
        for node, sign in ((v.a, 1), (v.b, -1)):
            if node != "0":
                j = index[node]
                matrix[j, k] = matrix[k, j] = sign
        rhs[k] = v.value
    return matrix, rhs


def _residual(x, parts, nodes, sources):
    """用较高精度计算 b − Ax，减小开路或平衡电桥中的抵消误差。"""
    with localcontext() as context:
        context.prec = 40
        voltages = {"0": Decimal(0), **dict(zip(nodes, map(Decimal, x)))}
        source_currents = {v.name: Decimal(x[i]) for i, v in enumerate(sources, len(nodes))}
        balance = dict.fromkeys(voltages, Decimal(0))
        constraints = []
        for p in parts:
            drop = voltages[p.a] - voltages[p.b]
            value = Decimal(float(p.value))
            if p.kind == "R":
                current = drop / value
            else:
                current = source_currents[p.name]
                constraints.append(value - drop)
            balance[p.a] -= current
            balance[p.b] += current
        return np.array([balance[n] for n in nodes] + constraints, dtype=float)


def _linear_solve(matrix, rhs, parts, nodes, sources):
    # 不同方程的量纲不同。行、列缩放后再检查条件数，避免单纯因单位而误判。
    rows = np.max(np.abs(matrix), axis=1)
    scaled = matrix / rows[:, None]
    cols = np.max(np.abs(scaled), axis=0)
    scaled /= cols
    if not np.isfinite(scaled).all() or np.linalg.cond(scaled) > 1e12:
        raise CircuitError("方程数值不稳定，无法可靠求解。请检查接线和阻值的数量级差异。")
    x = np.linalg.solve(scaled, rhs / rows) / cols
    # 迭代改进。用同一矩阵求修正量，不设统一的小电流截断阈值。
    for _ in range(2):
        if not np.isfinite(x).all():
            raise CircuitError("计算结果超过数值范围，请检查阻值和电源电压。")
        residual = _residual(x, parts, nodes, sources)
        if not np.any(residual):
            break
        improved = x + np.linalg.solve(scaled, residual / rows) / cols
        if np.array_equal(improved, x):
            break
        x = improved
    return x


def _measure(parts, voltages, source_currents):
    # 电压源构成无环的图。若电阻全部等电位，KCL 唯一允许的电源电流也是零。
    if all(voltages[p.a] == voltages[p.b] for p in parts if p.kind == "R"):
        source_currents = dict.fromkeys(source_currents, 0.0)
    currents, powers = {}, {}
    flows = defaultdict(list)
    for p in parts:
        drop = voltages[p.a] - voltages[p.b]
        if p.kind == "R":
            current = drop / float(p.value)
        else:
            current = source_currents[p.name]
            if not isclose(drop, p.value, rel_tol=1e-9, abs_tol=1e-14):
                raise CircuitError(f"{p.name} 的电压约束未通过校验，请检查电压的数量级差异。")
        power = drop * current
        if not all(map(isfinite, (drop, current, power))):
            raise CircuitError(f"{p.name} 的计算结果溢出，请调整输入数值。")
        if (drop != 0 and p.kind == "R" and current == 0) or (drop and current and not power):
            raise CircuitError(f"{p.name} 的计算结果过小，无法可靠表示。")
        currents[p.name], powers[p.name] = current, power
        flows[p.a].append(current)
        flows[p.b].append(-current)

    kcl_error = max(abs(fsum(values)) for values in flows.values())
    power_error = abs(fsum(powers.values()))
    # 绝对误差下限兼顾开路（理论电流为零）和舍入噪声。
    if (kcl_error > 1e-14 + 1e-9 * max(map(abs, currents.values())) or
            power_error > 1e-14 + 1e-9 * max(map(abs, powers.values()))):
        raise CircuitError("电流或功率守恒校验未通过，结果不可靠。请检查元件参数的数量级。")
    return Solution(voltages, currents, powers, kcl_error, power_error)


def solve(components: Iterable[Component]) -> Solution:
    """求解以字符串 '0' 为地的任意小型直流电阻网络。"""
    parts = list(components)
    try:
        nodes = _check_components(parts)
        sources = [p for p in parts if p.kind == "V"]
        _check_sources(sources)
        with np.errstate(over="raise", divide="raise", invalid="raise"):
            matrix, rhs = _assemble(parts, nodes, sources)
            x = _linear_solve(matrix, rhs, parts, nodes, sources)
        voltages = {"0": 0.0, **dict(zip(nodes, map(float, x)))}
        source_currents = {v.name: float(x[i]) for i, v in enumerate(sources, len(nodes))}
        return _measure(parts, voltages, source_currents)
    except np.linalg.LinAlgError as error:
        raise CircuitError("节点方程无唯一解，请检查接地和电压源回路。") from error
    except ArithmeticError as error:
        raise CircuitError("数值超出可计算范围，请检查电源电压和电阻的大小。") from error
