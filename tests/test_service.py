"""macOS 服务控制测试只使用临时记录，不停止真实进程。"""
import json
import sys

import pytest

if sys.platform != "darwin":
    pytest.skip("macOS launcher", allow_module_level=True)

import service


@pytest.mark.parametrize("data", [[], {}, {"pid": True, "port": 8503}, {"pid": 12, "port": 0}])
def test_invalid_service_state(tmp_path, monkeypatch, data):
    state = tmp_path / "service.json"
    state.write_text(json.dumps(data), encoding="utf-8")
    monkeypatch.setattr(service, "STATE", state)
    monkeypatch.setattr(service, "owns", lambda *_: pytest.fail("不应查询无效进程"))
    with pytest.raises(ValueError, match="服务记录无效"):
        service.existing("stop")


def test_stale_pid_is_never_stopped(tmp_path, monkeypatch):
    state = tmp_path / "service.json"
    state.write_text('{"pid": 42, "port": 8503}', encoding="utf-8")
    monkeypatch.setattr(service, "STATE", state)
    monkeypatch.setattr(service, "LOG", tmp_path / "test.log")
    monkeypatch.setattr(service, "owns", lambda *_: False)
    monkeypatch.setattr(service.os, "kill", lambda *_: pytest.fail("不得向其他程序发送信号"))
    assert service.existing("stop") == 0
    assert service.existing("start") is None
