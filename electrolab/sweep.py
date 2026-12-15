"""保持所有电源的有效值与相位不变，按对数频点重复交流求解。"""
import cmath
from dataclasses import dataclass
import math

import numpy as np

from .ac import angle, solve_ac, source_phasor
from .solver import CircuitError, SOURCE_RTOL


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
    parts = list(parts)
    source = next((p for p in parts if p.kind == "AC" and p.name == reference), None)
    if source is None:
        raise CircuitError(f"{start:.6g} Hz 处找不到参考源 {reference}。")
    if not source.value:
        raise CircuitError(f"{start:.6g} Hz 处参考源 {reference} 的有效值不能为零。")
    kind, name = output
    points = []
    for f in np.geomspace(start, stop, count):
        try:
            r = solve_ac(parts, float(f))
            values = {"node": r.voltages, "drop": r.drops, "current": r.currents}
            if kind not in values or name not in values[kind]:
                raise CircuitError("请选择已有的节点或支路。")
            drop = r.drops.get(reference)
            if drop is None or not cmath.isfinite(drop):
                raise CircuitError("参考源压降缺失或不是有限相量。")
            if not drop:
                raise CircuitError("参考源压降为零，无法计算响应。")
            target = source_phasor(source)
            if abs(drop - target) > SOURCE_RTOL * abs(target):
                raise CircuitError("参考源压降与设定相量不符。")
            if kind == "current" and name == r.uncertain_source:
                raise CircuitError(f"{name} 的端口电流精度不足，无法确定幅值与相角。")
            signal = values[kind][name]
            ratio = signal / drop
            if not cmath.isfinite(ratio) or (signal and not ratio):
                raise CircuitError("响应超出可表示范围。")
            mag = abs(ratio)
            points.append(Response(float(f), mag, 20*math.log10(mag) if mag else None, angle(ratio)))
        except CircuitError as exc:
            raise CircuitError(f"{f:.6g} Hz 处无法计算，参考源 {reference}。{exc}") from exc
        except ArithmeticError as exc:
            raise CircuitError(f"{f:.6g} Hz 处无法计算，参考源 {reference}。响应运算超出数值范围。") from exc
    return points
