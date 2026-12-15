"""按学生实际看到的数字复算欧姆定律。"""
from decimal import Decimal
import re

import pytest

from electrolab.bridge import evaluate
from electrolab.circuits import CASE_ROWS
from electrolab.ui import results


def formula(monkeypatch, rows):
    _, parts, result = evaluate({"circuit": {"rows": rows}})
    html = []
    monkeypatch.setattr(results.st, "html", html.append)
    results.principles(parts, result)
    return re.search(r"<b>(.*?)</b>", html[0]).group(1)


@pytest.mark.parametrize("voltage", ["12", "-12"])
def test_rounded_nodes_do_not_erase_drop(monkeypatch, voltage):
    v, r1, r2 = CASE_ROWS["串联分压电路"]
    text = formula(monkeypatch, [{**v, "value": voltage}, {**r1, "value": "1"},
                                 {**r2, "value": "1000000"}])
    match = re.search(r"([\d.-]+) μV ÷ ([\d.]+) Ω ≈ ([\d.-]+) μA", text)
    assert match, text
    drop, resistance, current = map(Decimal, match.groups())
    expected = Decimal(voltage) * 10**6 / 1000001
    assert abs(drop / resistance - current) < Decimal("1e-6")
    assert abs(current - expected) < Decimal("1e-6")


def test_formula_uses_recovered_local_drop(monkeypatch):
    rows = [dict(kind="V", name="V1", a="A", b="0", value="230"),
            dict(kind="V", name="V2", a="B", b="A", value="1e-14"),
            dict(kind="R", name="R", a="B", b="A", value="1e-9")]
    assert "1e-14 V ÷ 1 nΩ ≈ 10 μA" in formula(monkeypatch, rows)
