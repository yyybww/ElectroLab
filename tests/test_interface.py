"""覆盖内置案例、录入转换、示意图和 Streamlit 从正常到报错再恢复的流程。"""

from pathlib import Path
from xml.etree import ElementTree

import pytest
from streamlit.testing.v1 import AppTest

from electrolab.circuits import CASE_ROWS, read_rows
from electrolab.diagram import schematic
from electrolab.formatting import quantity
from electrolab.solver import CircuitError, Component, solve


@pytest.mark.parametrize("title,source_ma,node,voltage", [
    ("串并联混合电路", 6, "B", 6),
    ("串联分压电路", 4, "B", 8),
    ("并联分流电路", 10, "A", 12),
    ("非平衡电桥", 5, "C", 3),
])
def test_preset_to_diagram(title, source_ma, node, voltage):
    parts = read_rows(CASE_ROWS[title])
    result = solve(parts)
    assert result.currents["V1"] == pytest.approx(-source_ma / 1000)
    assert result.voltages[node] == pytest.approx(voltage)
    root = ElementTree.fromstring(schematic(parts, result))
    devices = root.findall('.//{*}g[@class="part"]')
    assert len(devices) == len(parts)
    assert {g.find("{*}title").text.split()[0] for g in devices} == {p.name for p in parts}


def test_custom_network_and_escaped_labels():
    parts = [Component("供电", "V", "A&B", "0", 5),
             Component("R<1>", "R", "A&B", "C", 200),
             Component("R2", "R", "A&B", "C", 200),
             Component("R3", "R", "C", "0", 150)]
    result = solve(parts)
    assert result.voltages["C"] == pytest.approx(3)
    root = ElementTree.fromstring(schematic(parts, result))
    assert "母线" in root.attrib["aria-label"]
    assert "R<1>" in list(root.itertext())


def test_read_rows_and_units():
    row = {"kind": "R", "name": " R1 ", "a": " A ", "b": "0", "value": "1.5e3"}
    assert read_rows([row]) == [Component("R1", "R", "A", "0", 1500)]
    assert quantity(.004, "A") == "4 mA"
    assert quantity(-.072, "W") == "-72 mW"
    assert quantity(1500, "Ω") == "1.5 kΩ"
    assert quantity(-0.0, "V") == "0 V"
    with pytest.raises(CircuitError, match="第 1 行"):
        read_rows([{**row, "value": "1k"}])


def test_streamlit_replaces_stale_results_and_recovers():
    path = Path(__file__).resolve().parents[1] / "app.py"
    app = AppTest.from_file(str(path), default_timeout=45)

    def render(rows):
        app.session_state["circuit"] = {"title": "串并联混合电路", "rows": rows}
        app.run()
        assert not app.exception
        return "".join(e.proto.body for e in app.get("html"))

    rows = CASE_ROWS["串并联混合电路"]
    assert "-72 mW" in render(rows)
    assert len(app.get("plotly_chart")) == 1
    failed = render([rows[0], {**rows[1], "value": 0}])
    assert "请检查电路" in failed and "仿真结果" not in failed
    assert not app.get("plotly_chart")
    assert "-48 mW" in render([rows[0], {**rows[1], "value": 2000}, *rows[2:]])


def test_balancing_bridge_hides_cross_current_arrow():
    parts = read_rows(CASE_ROWS["非平衡电桥"])
    before = schematic(parts, solve(parts))
    parts[2] = Component("R2", "R", "B", "0", 1000)
    parts[3] = Component("R3", "R", "A", "C", 1000)
    result = solve(parts)
    after = schematic(parts, result)
    assert "电桥电路图" in after
    assert result.currents["R5"] == 0
    assert before.count('class="flow"') == after.count('class="flow"') + 1
