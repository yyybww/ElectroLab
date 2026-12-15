"""项目本地的电路档案。只创建新快照，文件名由服务端生成。"""

from datetime import datetime
import json
from math import isfinite
from pathlib import Path
import re
from uuid import uuid4

from .circuits import scalar
from .solver import CircuitError

VAULT = Path(__file__).resolve().parents[1] / "circuits"
FILE_ID = re.compile(r"[0-9]{8}-[0-9]{6}-[0-9a-f]{12}\.json")
MAX_BYTES = 1024 * 1024
MAX_PARTS = 300
MAX_WIRES = 600


def _require(condition, message="电路文档格式有误。"):
    if not condition:
        raise CircuitError(message)


def _text(value, limit):
    return isinstance(value, str) and bool(value.strip()) and len(value) <= limit


def _position(item):
    return isinstance(item, dict) and all(
        type(item.get(k)) in (int, float) and -100000 <= item[k] <= 100000
        for k in ("x", "y")
    )


def validate_document(doc):
    """允许未完成或电气上有故障的电路，拒绝损坏的结构和未知端点。"""
    _require(isinstance(doc, dict) and doc.get("format") == "ElectroLab"
             and doc.get("version") in (2, 3), "请选择 ElectroLab 第 2 或 3 版电路 JSON。")
    ac = doc["version"] == 3
    if ac:
        _require(doc.get("mode") == "ac" and _text(doc.get("frequency"), 40),
                 "交流文档缺少模式或频率。")
    devices = ("AC", "R", "C", "L") if ac else ("V", "R")
    _require(_text(doc.get("title"), 60), "电路名称需要 1 至 60 个字符。")
    parts, wires, labels = doc.get("parts"), doc.get("wires"), doc.get("labels")
    _require(isinstance(parts, list) and len(parts) <= MAX_PARTS and
             isinstance(wires, list) and len(wires) <= MAX_WIRES and isinstance(labels, dict))
    ids, terminals = set(), set()
    for part in parts:
        _require(_position(part), "元件坐标无效。")
        kind, uid = part.get("kind"), part.get("id")
        _require(kind in (*devices, "G", "J") and type(part.get("rot")) in (int, float)
                 and part.get("rot") in (0, 90, 180, 270))
        _require(_text(uid, 24) and re.fullmatch(r"p[0-9]+", uid) and uid not in ids)
        ids.add(uid)
        terminals.add(uid + ".a")
        if kind == "AC":
            _require(_text(part.get("phase"), 40), "交流源缺少初相。")
        if kind in devices:
            terminals.add(uid + ".b")
            value = part.get("value")
            numeric = type(value) in (float, int) and len(str(value)) <= 40 and isfinite(value)
            _require(_text(part.get("name"), 16) and (_text(value, 40) or numeric))
    for wire in wires:
        _require(isinstance(wire, dict))
        uid, a, b = wire.get("id"), wire.get("a"), wire.get("b")
        _require(_text(uid, 24) and re.fullmatch(r"w[0-9]+", uid) and uid not in ids)
        ids.add(uid)
        _require(_text(a, 26) and _text(b, 26) and a in terminals and b in terminals
                 and a != b, "有导线连接了不存在的端点。")
        via = wire.get("via")
        _require(isinstance(via, list) and len(via) <= 64 and all(map(_position, via)))
    _require(all(k in terminals and _text(v, 16) for k, v in labels.items()), "节点标注无效。")
    return doc


def save_document(doc, directory=VAULT):
    payload = json.dumps(validate_document(doc), ensure_ascii=False, allow_nan=False, indent=2)
    if len(payload.encode()) > MAX_BYTES:
        payload = json.dumps(doc, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        _require(len(payload.encode()) <= MAX_BYTES, "电路文件不能超过 1 MiB。")
    directory.mkdir(exist_ok=True)
    _require(not directory.is_symlink(), "存档目录不能是符号链接。")
    name = datetime.now().strftime("%Y%m%d-%H%M%S-") + uuid4().hex[:12] + ".json"
    temp = directory / (name + ".tmp")
    with temp.open("x", encoding="utf-8", newline="") as f:
        f.write(payload)
    temp.replace(directory / name)
    return name


def read_document(name, directory=VAULT):
    _require(isinstance(name, str) and FILE_ID.fullmatch(name), "存档编号无效。")
    path = directory / name
    _require(not directory.is_symlink() and not path.is_symlink() and path.is_file()
             and path.stat().st_size <= MAX_BYTES, "存档不存在或大小异常。")
    data = json.loads(path.read_text(encoding="utf-8"),
                      parse_float=lambda text: scalar(text, "存档数值", limit=None))
    return validate_document(data)


def list_documents(directory=VAULT):
    entries = []
    if directory.is_symlink():
        return entries
    for path in sorted(directory.glob("*.json"), reverse=True):
        if not FILE_ID.fullmatch(path.name):
            continue
        try:
            doc = read_document(path.name, directory)
            time = datetime.strptime(path.name[:15], "%Y%m%d-%H%M%S")
        except (ValueError, OSError, RecursionError):
            continue
        entries.append({"id": path.name, "title": doc["title"],
                        "time": time.strftime("%Y-%m-%d %H:%M:%S")})
    return entries
