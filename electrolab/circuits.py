"""内置案例与表格数据转换。"""

from dataclasses import asdict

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


def read_rows(rows: list[dict]) -> list[Component]:
    parts = []
    for i, row in enumerate(rows, 1):
        try:
            value = float(row["value"])
        except (ValueError, TypeError, OverflowError, KeyError) as error:
            raise CircuitError(f"第 {i} 行的数值无效。请输入数字，例如 1500 或 1.5e3。") from error
        fields = [str(row.get(k, "")).strip() for k in ("name", "kind", "a", "b")]
        parts.append(Component(*fields, value))
    return parts
