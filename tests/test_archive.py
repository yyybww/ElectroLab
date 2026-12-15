"""只在临时目录测试项目存档。"""

import json
from pathlib import Path
import shutil
import subprocess

import pytest

from electrolab.bridge import evaluate, receive
from electrolab.circuits import CASE_ROWS
from electrolab.solver import CircuitError
from electrolab.storage import list_documents, read_document, save_document, validate_document


@pytest.fixture
def document():
    return {"version": 2, "format": "ElectroLab", "title": "试验 ①",
            "parts": [{"id": "p1", "kind": "R", "rot": 90, "x": -10, "y": 40,
                       "name": "R1", "value": "4700"},
                      {"id": "p2", "kind": "G", "rot": 0, "x": 30, "y": 180}],
            "wires": [{"id": "w1", "a": "p1.b", "b": "p2.a", "via": [{"x": 30, "y": 110}]}],
            "labels": {"p1.a": "A", "p1.b": "0", "p2.a": "0"}}


def test_versioned_storage_and_duplicate_requests(tmp_path, document):
    state = {}
    request = {"op": "save", "document": document, "token": "1"}
    receive(state, request, tmp_path)
    receive(state, request, tmp_path)
    assert len(list_documents(tmp_path)) == 1
    key = state["reply"]["id"]
    receive(state, {**request, "token": "2"}, tmp_path)
    assert len(list_documents(tmp_path)) == 2
    receive(state, {"op": "load", "id": key, "token": "3"}, tmp_path)
    assert state["reply"]["document"] == document


@pytest.mark.parametrize("bad", ["../foo.json", "/etc/passwd", "trial.json", None])
def test_only_local_ids(tmp_path, bad):
    with pytest.raises(CircuitError):
        read_document(bad, tmp_path)


def test_broken_archive(tmp_path, document):
    file = tmp_path / save_document(document, tmp_path)
    file.write_text("{", encoding="utf8")
    assert list_documents(tmp_path) == []
    document["wires"][0]["a"] = "p5.b"
    with pytest.raises(CircuitError):
        save_document(document, tmp_path)
    assert len(list(tmp_path.iterdir())) == 1


def test_large_archive_round_trip(tmp_path, document, monkeypatch):
    compact = json.dumps(document, ensure_ascii=False, separators=(",", ":")).encode()
    monkeypatch.setattr("electrolab.storage.MAX_BYTES", len(compact))
    name = save_document(document, tmp_path)
    assert read_document(name, tmp_path) == document
    document["title"] += "甲"
    with pytest.raises(CircuitError, match="1 MiB"):
        save_document(document, tmp_path)
    assert len(list(tmp_path.iterdir())) == 1


def test_simulation_response_tracks_requests():
    state = {}
    for token, title in enumerate(["故障 · 悬浮节点", "串联分压电路"]):
        receive(state, {"op": "run", "title": title, "token": str(token),
                        "rows": CASE_ROWS[title]})
        answer, _, result = evaluate(state)
        assert answer["token"] == str(token)
        if token == 0:
            assert "悬浮" in answer["error"] and result is None
        else:
            assert result.voltages["B"] == 8


@pytest.mark.skipif(not shutil.which("node"), reason="跨语言测试需要 Node.js")
def test_all_cases_graph_archive_and_netlist_agree():
    script = """
        import { readFileSync } from "node:fs";
        import { fromRows } from "./electrolab/ui/studio/presets.mjs";
        import { parseDocument, rowsOf } from "./electrolab/ui/studio/graph.mjs";
        const cases = JSON.parse(readFileSync(0, "utf8"));
        for (const [title, rows] of Object.entries(cases)) {
            const doc = parseDocument(JSON.stringify(fromRows(title, rows)));
            console.log(JSON.stringify({doc, rows:rowsOf(doc)}));
        }
    """
    run = subprocess.run(["node", "--input-type=module", "-e", script], encoding="utf-8",
                         cwd=Path(__file__).resolve().parents[1],
                         input=json.dumps(CASE_ROWS), capture_output=True, check=True)
    outputs = [json.loads(line) for line in run.stdout.splitlines()]
    assert len(outputs) == len(CASE_ROWS)
    for case in outputs:
        title = validate_document(case["doc"])["title"]
        assert case["rows"] == [{**row, "value": str(row["value"])} for row in CASE_ROWS[title]]


def test_pretty_archive_exact_byte_limit(tmp_path, document, monkeypatch):
    payload = json.dumps(document, ensure_ascii=False, indent=2).encode("utf-8")
    monkeypatch.setattr("electrolab.storage.MAX_BYTES", len(payload))
    key = save_document(document, tmp_path)
    assert (tmp_path / key).read_bytes() == payload
    assert read_document(key, tmp_path) == document


def test_raw_numeric_underflow_in_archive(tmp_path, document):
    name = save_document(document, tmp_path)
    path = tmp_path / name
    path.write_text(json.dumps(document).replace('"4700"', '1e-400'), encoding="utf-8")
    with pytest.raises(CircuitError, match="过小"):
        read_document(name, tmp_path)


def test_nonconsecutive_save_replay(tmp_path, document):
    state = {}
    a = dict(op="save", token="A", document=document)
    receive(state, a, tmp_path)
    first = state["reply"].copy()
    receive(state, a, tmp_path)
    receive(state, dict(op="list", token="B"), tmp_path)
    receive(state, a, tmp_path)
    assert state["reply"] == first
    assert len(list_documents(tmp_path)) == 1
    receive(state, dict(a, document=dict(document, title="新内容")), tmp_path)
    assert "不同" in state["reply"]["error"]
    assert read_document(first["id"], tmp_path) == document
    assert len(list_documents(tmp_path)) == 1


def test_failed_save_replay_then_explicit_retry(tmp_path, document, monkeypatch):
    state = {"save_token": "A"}
    calls = []

    def flaky(doc, directory):
        calls.append(doc)
        if len(calls) == 1:
            raise OSError("temporary")
        return save_document(doc, directory)

    monkeypatch.setattr("electrolab.bridge.save_document", flaky)
    a = dict(op="save", token="A", document=document)
    receive(state, a, tmp_path)
    failure = state["reply"].copy()
    assert "error" in failure
    receive(state, dict(op="list", token="B"), tmp_path)
    receive(state, a, tmp_path)
    assert state["reply"] == failure and len(calls) == 1
    receive(state, dict(a, token=state["save_token"]), tmp_path)
    assert "id" in state["reply"] and len(calls) == 2
    receive(state, a, tmp_path)
    assert len(list_documents(tmp_path)) == 1 and len(calls) == 2


def test_save_window_expiry_and_new_session(tmp_path, document, monkeypatch):
    import electrolab.bridge as bridge
    monkeypatch.setattr(bridge, "SAVE_HISTORY_LIMIT", 2)
    state = {"save_token": "A"}
    a = dict(op="save", token="A", document=document)
    for _ in range(3):
        receive(state, dict(a, token=state["save_token"]), tmp_path)
    assert len(state["save_history"]) == 2
    assert len(list_documents(tmp_path)) == 3
    fresh = {"save_token": "new"}
    for session in (state, fresh):
        valid = session["save_token"]
        receive(session, a, tmp_path)
        assert "过期" in session["reply"]["error"]
        assert session["save_token"] == valid
    receive(fresh, dict(a, token="new"), tmp_path)
    assert len(list_documents(tmp_path)) == 4
    assert "id" in fresh["reply"]


def test_interrupted_save_is_not_silently_retried(tmp_path, document, monkeypatch):
    state = {"save_token": "A"}

    def interrupted(doc, directory):
        save_document(doc, directory)
        raise RuntimeError("回复中断")

    monkeypatch.setattr("electrolab.bridge.save_document", interrupted)
    a = dict(op="save", token="A", document=document)
    with pytest.raises(RuntimeError):
        receive(state, a, tmp_path)
    receive(state, a, tmp_path)
    assert "先检查" in state["reply"]["error"]
    assert len(list_documents(tmp_path)) == 1
