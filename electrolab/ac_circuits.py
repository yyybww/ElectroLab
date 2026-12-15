"""交流案例及输入换算。画布电容使用 μF，电感使用 mH。"""
import math

from .ac import ACPart
from .solver import CircuitError


def _row(kind, a, b, value, name=None):
    row = dict(kind=kind, name=name or kind+"1", a=a, b=b, value=str(value))
    if kind == "AC":
        row["phase"] = "0"
    return row


_source = _row("AC", "A", "0", 10)
_series = _row("R", "A", "B", 1000)
AC_CASES = {
    "RC 低通滤波": [_source, _series, _row("C", "B", "0", 0.1)],
    "RL 高通滤波": [_source, _series, _row("L", "B", "0", 100)],
    "RLC 串联谐振": [_source, _row("R", "A", "B", 20), _row("L", "B", "C", 10),
                     _row("C", "C", "0", 1)],
    "RLC 并联谐振": [_source, _row("R", "A", "0", 1000), _row("L", "A", "0", 10),
                     _row("C", "A", "0", 1)],
    "阻容感混联": [_source, _row("R", "A", "B", 220), _row("L", "B", "0", 50),
                   _row("C", "B", "0", 0.22)],
    "纯电阻交流": [_source, _row("R", "A", "0", 1000)],
}


def scalar(value, label):
    try:
        if type(value) not in (str, int, float) or len(str(value)) > 40:
            raise ValueError
        x = float(value)
        if not math.isfinite(x):
            raise ValueError
        return x
    except (ValueError, OverflowError) as exc:
        raise CircuitError(f"{label} 需要填写有限实数，请不要附加单位。") from exc


def ac_parts(rows):
    parts = []
    for r in rows:
        k = r["kind"]
        scale = {"L": 1e-3, "C": 1e-6}.get(k, 1)
        value = scalar(r["value"], r["name"]) * scale
        phase = scalar(r.get("phase", 0), "初相角") if k == "AC" else 0
        parts.append(ACPart(r["name"], k, r["a"], r["b"], value, phase))
    return parts


def signals(result):
    """测量名称映射到有效值相量，使用数组保留任意名称。"""
    return [{"name": f"{label} · {k}", "kind": kind, "unit": unit, "re": z.real, "im": z.imag}
            for kind, label, unit, values in (("node", "节点", "V", result.voltages),
                                              ("drop", "压降", "V", result.drops),
                                              ("current", "电流", "A", result.currents))
            for k, z in values.items() if not (kind == "node" and k == "0")
            and not (kind == "current" and k == result.uncertain_source)]
