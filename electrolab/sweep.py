"""保持所有电源的有效值与相位不变，按对数频点重复交流求解。"""
import cmath
from dataclasses import dataclass
import math

import numpy as np

from .ac import angle, solve_ac
from .solver import CircuitError


@dataclass(frozen=True)
class Response:
    frequency: float
    magnitude: float
    db: float | None
    phase: float | None


def sweep(parts, reference, output, start, stop, count):
    if not (math.isfinite(start) and math.isfinite(stop) and 0 < start < stop):
        raise CircuitError("请设置正的起始频率，并确保终止频率大于起始频率。")
    if type(count) is not int or not 2 <= count <= 501:
        raise CircuitError("扫频点数必须在 2 到 501 之间。")
    if not any(p.kind == "AC" and p.name == reference and p.value for p in parts):
        raise CircuitError("参考源的有效值不能为零。")
    kind, name = output
    points = []
    for f in np.geomspace(start, stop, count):
        try:
            r = solve_ac(parts, float(f))
            values = {"node": r.voltages, "drop": r.drops, "current": r.currents}
            if kind not in values or name not in values[kind]:
                raise CircuitError("请选择已有的节点或支路。")
            ratio = values[kind][name] / r.drops[reference]
            if not cmath.isfinite(ratio):
                raise CircuitError("响应超出可表示范围。")
            mag = abs(ratio)
            points.append(Response(float(f), mag, 20*math.log10(mag) if mag else None, angle(ratio)))
        except CircuitError as exc:
            raise CircuitError(f"{f:.6g} Hz 处无法计算。{exc}") from exc
    return points
