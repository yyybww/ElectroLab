"""单频交流 MNA。内部使用 SI 单位和余弦有效值相量。"""
import cmath
from collections import defaultdict
from dataclasses import dataclass
import math

import numpy as np

from .solver import (CircuitError, Component, _check_components,
                     _check_local_kcl, _check_reference_change, _retry_reference)


@dataclass(frozen=True)
class ACPart(Component):
    phase: float = 0.0  # 电源初相，单位为度


@dataclass(frozen=True)
class ACResult:
    frequency: float
    voltages: dict[str, complex]
    drops: dict[str, complex]
    currents: dict[str, complex]
    impedances: dict[str, complex]
    powers: dict[str, complex]
    kcl_error: float
    power_error: float
    open_branches: frozenset[str]
    uncertain_source: str | None
    uncertain_signals: frozenset[tuple[str, str]] = frozenset()

    def power_factor(self, name):
        s = self.powers[name]
        return abs(s.real) / abs(s) if s else None


def angle(z):
    return math.degrees(cmath.phase(z)) if z else None


def _finite(x):
    return type(x) in (float, int) and abs(x) <= 1e100 and math.isfinite(x)


def _validate(parts, frequency):
    if not _finite(frequency) or frequency <= 0:
        raise CircuitError("频率必须为有限正数，单位为 Hz。")
    topology = []
    for p in parts:
        if not isinstance(p, ACPart) or p.kind not in ("AC", "R", "L", "C"):
            raise CircuitError("交流模式仅支持正弦电源、电阻、电感和电容。")
        if not _finite(p.value) or p.value < 0 or (p.kind != "AC" and not p.value):
            raise CircuitError(f"{p.name} 参数无效。R、L、C 必须大于零，电源有效值不能为负。")
        if not _finite(p.phase) or abs(p.phase) > 1e9:
            raise CircuitError(f"{p.name} 初相角无效。")
        # 复用已有端点、标识符和接地检查，不在直流求解器中引入复数。
        topology.append(Component(p.name, "V" if p.kind == "AC" else "R", p.a, p.b, p.value))
    nodes = _check_components(topology)
    if not any(p.kind == "AC" for p in parts):
        raise CircuitError("请添加正弦交流电压源。")
    return nodes


def impedance(p, omega):
    if p.kind == "R":
        return complex(p.value)
    if p.kind == "L":
        return 1j * omega * p.value
    return 1 / (1j * omega * p.value)


def solve_ac(parts, frequency):
    parts = list(parts)
    nodes = _validate(parts, frequency)
    try:
        with np.errstate(over="raise", invalid="raise", divide="raise"):
            return _solve(parts, frequency, nodes)
    except np.linalg.LinAlgError as exc:
        raise CircuitError("交流矩阵奇异，请检查电源约束冲突、重复电源或无损谐振。") from exc
    except ArithmeticError as exc:
        raise CircuitError("交流参数量级异常，请检查频率、元件数值与单位。") from exc


def source_phasor(source):
    phase = math.remainder(source.phase, 360)
    # 半周的两个等价端点统一取 +180°，整周归零不属于角度下溢。
    radians = math.radians(180 if phase == -180 else phase)
    if phase and not radians:
        raise CircuitError(f"{source.name} 的非零初相角换算为弧度后过小，无法可靠表示。")
    return cmath.rect(source.value, radians)


def _open_branches(parts, sources, local):
    """去掉一条边后两端不再连通，则该边是割边，跨割集的净电流必为零。"""
    graph = defaultdict(list)
    for p in parts:
        graph[p.a].append((p.b, p.name))
        graph[p.b].append((p.a, p.name))
    opened = set()
    for p in parts:
        seen = {p.a}
        todo = [p.a]
        while todo and p.b not in seen:
            for other, name in graph[todo.pop()]:
                if name != p.name and other not in seen:
                    seen.add(other)
                    todo.append(other)
        if p.b not in seen:
            opened.add(p.name)
            if len(sources) == 1 and p.kind == "AC":
                # 已排除奇异解。唯一激励无返回路径，两侧的无源网络各自等电位。
                a, b = local[p.a], local[p.b]
                for node in local:
                    local[node] = a if node in seen else b
                return frozenset(q.name for q in parts)
    return frozenset(opened)


def _check_port(parts, source, currents, opened, drops):
    """单源端口两侧独立按 KCL 复算，用局部支路电流的浮点间距判断抵消。"""
    if source.name in opened or not source.value:
        return None
    estimates = []
    for node, sign in ((source.a, -1), (source.b, 1)):
        terms = [sign * (1 if p.a == node else -1) * currents[p.name]
                 for p in parts if p != source and node in (p.a, p.b)]
        total = complex(math.fsum(i.real for i in terms), math.fsum(i.imag for i in terms))
        spacing = math.ulp(math.fsum(map(abs, terms)))
        estimates.append((total, spacing))
    (i, spacing), (j, _) = sorted(estimates, key=lambda item: item[1])
    if opened:
        # 悬空支路的舍入噪声可能远大于并联高阻负载的真实电流。
        currents[source.name] = i
    raw = currents[source.name]
    # 内部并联 LC 的大电流可能根本不经过源端。按复功率守恒把各支路
    # 的无功折算到源端，估计相互抵消后端口电流还能否分辨。
    reactive = [abs(drops[p.name]) * abs(currents[p.name]) / source.value
                for p in parts if p.kind in ("L", "C")]
    if reactive:
        spacing = max(spacing, math.ulp(math.fsum(reactive)))
    if (not raw or abs(raw) <= 8 * spacing or
            max(abs(raw - i), abs(raw - j)) > 1e-8 * abs(raw)):
        return source.name
    return None


def _uncertain_signals(parts, source, flows, drops, currents, opened):
    """端口抵消时，标记同样淹没在局部舍入误差中的支路及其对地电压。"""
    if source is None:
        return frozenset()
    hidden = {("current", source)}
    spacing = {n: math.ulp(math.fsum(map(abs, terms))) for n, terms in flows.items()}
    for p in parts:
        if p.kind == "AC" or p.name in opened:
            continue
        # 有明确激励压降的高阻支路仍有可信的微小电流。
        if (abs(currents[p.name]) <= 8 * max(spacing[p.a], spacing[p.b])
                and abs(drops[p.name]) <= 8 * math.ulp(abs(drops[source]))):
            hidden.update((("current", p.name), ("drop", p.name)))
            if "0" in (p.a, p.b):
                hidden.add(("node", p.b if p.a == "0" else p.a))
    return frozenset(hidden)


def _solve(parts, frequency, nodes, ground="0", original=None):
    sources = [p for p in parts if p.kind == "AC"]
    index = {node: i for i, node in enumerate(nodes)}
    n = len(nodes)
    matrix = np.zeros((n + len(sources),) * 2, dtype=complex)
    rhs = np.zeros(len(matrix), dtype=complex)
    # 按叠加前的支路导纳定标，避免并联 LC 的舍入残量被放大为正常行。
    scales = np.ones(len(matrix))
    scales[:n] = 0
    z = {}
    for p in parts:
        if p.kind == "AC":
            continue
        z[p.name] = impedance(p, math.tau * frequency)
        y = 1 / z[p.name]
        if not cmath.isfinite(y) or not y:
            raise ArithmeticError
        for a, b in ((p.a, p.b), (p.b, p.a)):
            if a in index:
                scales[index[a]] += abs(y)
                matrix[index[a], index[a]] += y
                if b in index:
                    matrix[index[a], index[b]] -= y
    for k, p in enumerate(sources, n):
        for node, sign in ((p.a, 1), (p.b, -1)):
            if node in index:
                scales[index[node]] = max(scales[index[node]], 1)
                matrix[index[node], k] = matrix[k, index[node]] = sign
        rhs[k] = source_phasor(p)

    # 行缩放后检查近奇异矩阵，避免把无唯一解的电路显示为巨大读数。
    if not scales.all():
        raise np.linalg.LinAlgError
    scaled = matrix / scales[:, None]
    if np.linalg.cond(scaled) > 1e13:
        raise np.linalg.LinAlgError
    x = np.linalg.solve(scaled, rhs / scales)
    if not np.isfinite(x).all():
        raise ArithmeticError
    local = {ground: 0j, **{node: complex(x[i]) for node, i in index.items()}}
    retry = _retry_reference(sources, rhs[n:], local, ground)
    if retry is not None:
        # 重解整个网络，让测量信号和参考源使用同一组局部电位。
        nodes = ["0" if node == retry else node for node in nodes]
        return _solve(parts, frequency, nodes, retry, local)
    if original is not None:
        _check_reference_change(parts, original, local)
    opened = _open_branches(parts, sources, local)
    drops = {p.name: 0j if p.name in opened and p.kind != "AC" else local[p.a] - local[p.b]
             for p in parts}
    v = {node: value - local["0"] for node, value in local.items()}
    if not all(map(cmath.isfinite, v.values())):
        raise CircuitError("对地电压超出可表示范围。")
    currents = {p.name: 0j if p.name in opened else complex(x[k]) for k, p in enumerate(sources, n)}
    currents.update({name: drops[name] / value for name, value in z.items()})
    uncertain = _check_port(parts, sources[0], currents, opened, drops) if len(sources) == 1 else None
    powers = {name: u * currents[name].conjugate() for name, u in drops.items()}
    # 有限非零阻抗上有压降时，电流和复功率不能因浮点下溢消失。
    for name in z:
        if drops[name] and (not currents[name] or not powers[name]):
            raise CircuitError(f"{name} 的交流结果过小，无法可靠表示。")
    flows = defaultdict(list)
    for p in parts:
        flows[p.a].append(currents[p.name])
        flows[p.b].append(-currents[p.name])
    kcl, power = _check_local_kcl(flows), abs(sum(powers.values()))
    if (not all(cmath.isfinite(q) for q in [*currents.values(), *powers.values()])
            or kcl > 1e-12 + 1e-8 * sum(map(abs, currents.values()))
            or power > 1e-12 + 1e-8 * sum(map(abs, powers.values()))):
        raise CircuitError("交流解未通过守恒校验，请检查数值量级。")
    hidden = _uncertain_signals(parts, uncertain, flows, drops, currents, opened)
    return ACResult(frequency, v, drops, currents, z, powers, kcl, power, opened, uncertain, hidden)
