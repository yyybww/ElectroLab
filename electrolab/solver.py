"""直流改进节点分析法（MNA）。使用 V、A、Ω、W，独立于界面。"""

from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal, localcontext
from fractions import Fraction
from math import fsum, isclose, isfinite, ulp
from numbers import Real
from typing import Iterable

import numpy as np


SOURCE_RTOL = 1e-9  # 对每个源自身的电压或相量取相对误差，不设绝对下限。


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
    drops: dict[str, float]   # 局部压降可能小于对地电压的浮点间距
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
            if node in index:
                j = index[node]
                matrix[j, k] = matrix[k, j] = sign
        rhs[k] = v.value
    return matrix, rhs


def _residual(x, parts, nodes, sources, ground):
    """用较高精度计算 b − Ax，减小开路或平衡电桥中的抵消误差。"""
    with localcontext() as context:
        context.prec = 40
        voltages = {ground: Decimal(0), **dict(zip(nodes, map(Decimal, x)))}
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


def _linear_solve(matrix, rhs, parts, nodes, sources, ground):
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
        residual = _residual(x, parts, nodes, sources, ground)
        if not np.any(residual):
            break
        improved = x + np.linalg.solve(scaled, residual / rows) / cols
        if np.array_equal(improved, x):
            break
        x = improved
    return x


def _retry_reference(sources, expected, potentials, ground):
    """逐源比较有符号压差（交流为相量）。仅对可能来自大数相减的误差换参考点一次。"""
    # 四个浮点间距只用于决定能否重试，第二次求解仍须通过原相对误差检查。
    for source, target in zip(sources, expected, strict=True):
        a, b = potentials[source.a], potentials[source.b]
        error = abs((a - b) - target)
        if error <= SOURCE_RTOL * abs(target):
            continue
        if (ground == "0" and "0" not in (source.a, source.b)
                and error <= 4 * max(ulp(abs(a)), ulp(abs(b)))):
            return source.b
        raise CircuitError(f"{source.name} 的电压约束未通过校验，无法可靠分辨两端压差。")
    return None


def _check_reference_change(parts, original, local):
    """换参考点不能牺牲原本能分辨的节点电压或其他支路的压降。"""
    for node, before in original.items():
        after = local[node] - local["0"]
        if abs(after - before) > SOURCE_RTOL * abs(before):
            raise CircuitError(f"节点 {node} 换参考点前后的电压不一致，精度不足。")

    for p in parts:
        if p.kind in ("V", "AC"):
            continue  # 新解的电源压降已逐个与输入值核对。
        before = original[p.a] - original[p.b]
        after = local[p.a] - local[p.b]
        if abs(after - before) <= SOURCE_RTOL * abs(before):
            continue
        # 允许恢复原先分辨不了的压降，但新解必须能分辨该压降本身。
        # 浮点间距只估计减法精度，不能作为允许丢掉整段压降的绝对容差。
        old_spacing = max(ulp(abs(original[p.a])), ulp(abs(original[p.b])))
        new_spacing = max(ulp(abs(local[p.a])), ulp(abs(local[p.b])))
        if (not after or new_spacing > SOURCE_RTOL * abs(after)
                or abs(after - before) > 4 * old_spacing):
            raise CircuitError(f"{p.name} 换参考点前后的支路压降不一致，精度不足。")


def _check_local_kcl(flows):
    """逐节点检查流入和流出，其他节点的大电流不参与本节点的误差尺度。"""
    largest = 0.0
    for node, terms in flows.items():
        residual = abs(complex(fsum(i.real for i in terms), fsum(i.imag for i in terms)))
        if residual > 1e-8 * fsum(map(abs, terms)):
            raise CircuitError(f"节点 {node} 局部电流守恒校验未通过，支路精度不足。")
        largest = max(largest, residual)
    return largest


def _check_zero_solution(parts):
    """假设所有电阻压降为零，用输入的精确有理数检查每条回路是否自洽。"""
    graph = defaultdict(list)
    for p in parts:
        drop = Fraction(float(p.value)) if p.kind == "V" else 0
        graph[p.a].append((p.b, -drop))
        graph[p.b].append((p.a, drop))
    potentials = {"0": 0}
    todo = ["0"]
    while todo:
        node = todo.pop()
        for other, delta in graph[node]:
            target = potentials[node] + delta
            if other not in potentials:
                potentials[other] = target
                todo.append(other)
            elif potentials[other] != target:
                raise CircuitError("电阻压降的精度不足，无法确认零电流解。")


def _measure(parts, potentials, source_currents):
    drops = {p.name: potentials[p.a] - potentials[p.b] for p in parts}
    voltages = {node: v - potentials["0"] for node, v in potentials.items()}
    if not all(map(isfinite, voltages.values())):
        raise CircuitError("对地电压超出可表示范围。")
    # 只有精确验证零电流解后，才可消除开路中的电源电流舍入噪声。
    if all(drops[p.name] == 0 for p in parts if p.kind == "R"):
        _check_zero_solution(parts)
        source_currents = dict.fromkeys(source_currents, 0.0)
    currents, powers = {}, {}
    flows = defaultdict(list)
    for p in parts:
        drop = drops[p.name]
        if p.kind == "R":
            current = drop / float(p.value)
        else:
            current = source_currents[p.name]
        power = drop * current
        if not all(map(isfinite, (drop, current, power))):
            raise CircuitError(f"{p.name} 的计算结果溢出，请调整输入数值。")
        if (drop != 0 and p.kind == "R" and current == 0) or (drop and current and not power):
            raise CircuitError(f"{p.name} 的计算结果过小，无法可靠表示。")
        currents[p.name], powers[p.name] = current, power
        flows[p.a].append(current)
        flows[p.b].append(-current)

    kcl_error = _check_local_kcl(flows)
    power_error = abs(fsum(powers.values()))
    # 绝对误差下限兼顾开路（理论电流为零）和舍入噪声。
    if (kcl_error > 1e-14 + 1e-9 * max(map(abs, currents.values())) or
            power_error > 1e-14 + 1e-9 * max(map(abs, powers.values()))):
        raise CircuitError("电流或功率守恒校验未通过，结果不可靠。请检查元件参数的数量级。")
    return Solution(voltages, drops, currents, powers, kcl_error, power_error)


def solve(components: Iterable[Component]) -> Solution:
    """求解以字符串 '0' 为地的任意小型直流电阻网络。"""
    parts = list(components)
    try:
        nodes = _check_components(parts)
        sources = [p for p in parts if p.kind == "V"]
        _check_sources(sources)
        with np.errstate(over="raise", divide="raise", invalid="raise"):
            ground = "0"
            original = None
            while True:
                matrix, rhs = _assemble(parts, nodes, sources)
                x = _linear_solve(matrix, rhs, parts, nodes, sources, ground)
                potentials = {ground: 0.0, **dict(zip(nodes, map(float, x)))}
                retry = _retry_reference(sources, rhs[len(nodes):], potentials, ground)
                if retry is None:
                    break
                original = potentials
                nodes = ["0" if node == retry else node for node in nodes]
                ground = retry
        if original is not None:
            _check_reference_change(parts, original, potentials)
        source_currents = {v.name: float(x[i]) for i, v in enumerate(sources, len(nodes))}
        return _measure(parts, potentials, source_currents)
    except np.linalg.LinAlgError as error:
        raise CircuitError("节点方程无唯一解，请检查接地和电压源回路。") from error
    except ArithmeticError as error:
        raise CircuitError("数值超出可计算范围，请检查电源电压和电阻的大小。") from error
