"""Streamlit 与画布之间只交换显式操作。拖动和缩放不触发 Python 重跑。"""

from .ac import solve_ac
from .ac_circuits import ac_parts, signals
from .circuits import CASE_ROWS, read_rows, scalar
from .solver import CircuitError, solve
from .storage import MAX_PARTS, VAULT, list_documents, read_document, save_document


def receive(state, request, directory=VAULT):
    """每个请求最多执行一次，防止 Streamlit 重跑时重复写入存档。"""
    if not isinstance(request, dict):
        return
    token = request.get("token")
    if not isinstance(token, str) or token == state.get("reply", {}).get("token"):
        return
    op = request.get("op")
    reply = {"op": op, "token": token}
    try:
        if op == "run":
            state["circuit"] = {"title": request.get("title"), "rows": request.get("rows"),
                                "token": token, "mode": request.get("mode", "dc"),
                                "frequency": request.get("frequency")}
        elif op == "save":
            reply["id"] = save_document(request.get("document"), directory)
        elif op == "list":
            reply["items"] = list_documents(directory)
        elif op == "load":
            reply["document"] = read_document(request.get("id"), directory)
        else:
            raise CircuitError("无法识别该操作。")
    except CircuitError as error:
        reply["error"] = str(error)
    except (OSError, ValueError, RecursionError):
        reply["error"] = "读写存档失败，请检查项目的 circuits 目录及文件内容。"
    state["reply"] = reply


def evaluate(state):
    first = next(iter(CASE_ROWS))
    circuit = state.get("circuit", {"title": first, "rows": CASE_ROWS[first]})
    answer = {"token": circuit.get("token", "initial")}
    try:
        rows = circuit["rows"]
        if (not isinstance(rows, list) or len(rows) > MAX_PARTS or
                any(not isinstance(row, dict) or
                    any(not isinstance(row.get(k), str) or len(row[k]) > 16
                        for k in ("kind", "name", "a", "b")) or
                    type(row.get("value")) not in (str, float, int) or
                    len(str(row["value"])) > 40 for row in rows)):
            raise CircuitError("元件表格式或大小有误，请检查元件名称、端点和数值。")
        if circuit.get("mode") == "ac":
            parts = ac_parts(rows)
            result = solve_ac(parts, scalar(circuit["frequency"], "频率"))
            answer.update(ac=True, frequency=result.frequency, signals=signals(result),
                          voltages={k: abs(z) for k, z in result.voltages.items()},
                          currents={k: abs(z) for k, z in result.currents.items()
                                    if k != result.uncertain_source})
            return answer, parts, result
        parts = read_rows(rows)
        result = solve(parts)
    except CircuitError as error:
        answer["error"] = str(error)
        return answer, [], None
    answer.update(voltages=result.voltages, currents=result.currents, powers=result.powers)
    return answer, parts, result
