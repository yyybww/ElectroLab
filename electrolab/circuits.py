"""内置案例与表格数据转换。"""

from dataclasses import asdict
from math import isfinite

from .solver import CircuitError, Component

CASES = {
    "串并联混合电路": [
        Component("V1", "V", "A", "0", 12),
        Component("R1", "R", "A", "B", 1000),
        Component("R2", "R", "B", "0", 1500),
        Component("R3", "R", "B", "0", 3000),
    ],
    "串联分压电路": [
        Component("V1", "V", "A", "0", 12),
        Component("R1", "R", "A", "B", 1000),
        Component("R2", "R", "B", "0", 2000),
    ],
    "并联分流电路": [
        Component("V1", "V", "A", "0", 12),
        Component("R1", "R", "A", "0", 2000),
        Component("R2", "R", "A", "0", 3000),
    ],
    "非平衡电桥": [
        Component("V1", "V", "A", "0", 7),
        Component("R1", "R", "A", "B", 1000),
        Component("R2", "R", "B", "0", 2000),
        Component("R3", "R", "A", "C", 2000),
        Component("R4", "R", "C", "0", 1000),
        Component("R5", "R", "B", "C", 1000),
    ],
    "惠斯通电桥（平衡）": [
        Component("V1", "V", "A", "0", 10),
        Component("R1", "R", "A", "B", 1000),
        Component("R2", "R", "B", "0", 1000),
        Component("R3", "R", "A", "C", 2000),
        Component("R4", "R", "C", "0", 2000),
        Component("R5", "R", "B", "C", 1000),
    ],
    "双电源供电": [
        Component("V1", "V", "A", "0", 12),
        Component("R1", "R", "A", "B", 1000),
        Component("R3", "R", "B", "0", 500),
        Component("R2", "R", "C", "B", 1000),
        Component("V2", "V", "C", "0", 6),
    ],
    "开路支路": [
        Component("V1", "V", "A", "0", 9),
        Component("R1", "R", "A", "B", 1000),
    ],
    "故障 · 悬浮节点": [
        Component("V1", "V", "A", "0", 12),
        Component("R1", "R", "A", "0", 1000),
        Component("R2", "R", "C", "D", 2000),
    ],
    "故障 · 电源短路": [
        Component("V1", "V", "0", "0", 12),
        Component("R1", "R", "A", "0", 1000),
    ],
    "故障 · 电源冲突": [
        Component("V1", "V", "A", "0", 12),
        Component("V2", "V", "A", "0", 5),
    ],
}
CASE_ROWS = {title: [asdict(c) for c in parts] for title, parts in CASES.items()}


def scalar(value, label, *, limit=40):
    """保留原始有效数字，以区分写出的零和转换时下溢的非零数。"""
    try:
        if type(value) not in (str, int, float) or (limit and len(str(value)) > limit):
            raise ValueError
        x = float(value)
        if not isfinite(x):
            raise ValueError
    except (ValueError, OverflowError) as exc:
        raise CircuitError(f"{label} 需要填写有限实数，请不要附加单位。") from exc
    if x == 0 and isinstance(value, str):
        mantissa = value.lower().partition("e")[0]
        if any(c.isdecimal() and int(c) for c in mantissa):
            raise CircuitError(f"{label} 的非零输入过小，转换为浮点数会变成零，请调整数值或单位。")
    return x


def read_rows(rows: list[dict]) -> list[Component]:
    parts = []
    for i, row in enumerate(rows, 1):
        value = scalar(row.get("value"), f"第 {i} 行 {row.get('name', '')}")
        fields = [str(row.get(k, "")).strip() for k in ("name", "kind", "a", "b")]
        parts.append(Component(*fields, value))
    return parts
