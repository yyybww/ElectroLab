"""Streamlit 与画布之间只交换显式操作。拖动和缩放不触发 Python 重跑。"""

from hashlib import sha256
import json
from uuid import uuid4

from .ac import solve_ac
from .ac_circuits import ac_parts, signals
from .circuits import CASE_ROWS, read_rows, scalar
from .solver import CircuitError, solve
from .storage import MAX_PARTS, VAULT, list_documents, read_document, save_document


SAVE_HISTORY_LIMIT = 64


def _save_once(state, request, directory):
    """会话只接受当前签发的保存令牌。直接调用未初始化会话的网桥时仅保证窗口内去重。"""
    token = request["token"]
    doc = request.get("document")
    digest = sha256(json.dumps(doc, sort_keys=True, separators=(",", ":")).encode()).digest()
    history = state.setdefault("save_history", {})
    if token in history:
        previous, outcome = history[token]
        if previous != digest:
            raise CircuitError("同一保存令牌对应不同内容，请重新点击保存。")
        return outcome
    if "save_token" in state:
        if token != state["save_token"]:
            raise CircuitError("保存请求已过期，请先检查存档，再重新保存。")
        state["save_token"] = uuid4().hex
    # 写入前先占用令牌。即使文件已落盘、回复却中断，重跑也不会再次写入。
    if len(history) >= SAVE_HISTORY_LIMIT:
        del history[next(iter(history))]
    history[token] = digest, {"error": "上次保存结果未知，请先检查存档，再决定是否重新保存。"}
    try:
        outcome = {"id": save_document(doc, directory)}
    except CircuitError as exc:
        outcome = {"error": str(exc)}
    except (OSError, ValueError, RecursionError):
        outcome = {"error": "保存失败，请检查项目的 circuits 目录，再重新点击保存。"}
    history[token] = digest, outcome
    return outcome


def receive(state, request, directory=VAULT):
    """普通请求忽略相邻重跑。保存请求另按会话令牌重放原结果。"""
    if not isinstance(request, dict):
        return
    token = request.get("token")
    op = request.get("op")
    if not isinstance(token, str) or not 1 <= len(token) <= 128:
        return
    if op != "save" and token == state.get("reply", {}).get("token"):
        return
    reply = {"op": op, "token": token}
    try:
        if op == "run":
            state["circuit"] = {"title": request.get("title"), "rows": request.get("rows"),
                                "token": token, "mode": request.get("mode", "dc"),
                                "frequency": request.get("frequency")}
        elif op == "save":
            reply.update(_save_once(state, request, directory))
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
                          voltages={k: abs(z) for k, z in result.voltages.items()
                                    if ("node", k) not in result.uncertain_signals},
                          currents={k: abs(z) for k, z in result.currents.items()
                                    if ("current", k) not in result.uncertain_signals})
            return answer, parts, result
        parts = read_rows(rows)
        result = solve(parts)
    except CircuitError as error:
        answer["error"] = str(error)
        return answer, [], None
    answer.update(voltages=result.voltages, currents=result.currents, powers=result.powers)
    return answer, parts, result
