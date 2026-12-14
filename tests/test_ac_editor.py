import json
import shutil
import subprocess
from pathlib import Path

import pytest

from electrolab.ac_circuits import AC_CASES
from electrolab.bridge import evaluate, receive
from electrolab.storage import read_document, save_document


@pytest.mark.parametrize("title", AC_CASES)
def test_ac_bridge(title):
    state = {}
    receive(state, {"token": "a", "op": "run", "mode": "ac", "frequency": "1000",
                    "rows": AC_CASES[title]})
    answer, parts, result = evaluate(state)
    assert answer["ac"] and result.frequency == 1000
    assert len(answer["signals"]) == len(result.voltages)-1 + 2*len(parts)
    assert result.power_error < 1e-12
    json.dumps(answer, allow_nan=False)
    if title == "RC 低通滤波":
        assert result.voltages["B"] == pytest.approx(10/(1+0.2j*3.141592653589793))


@pytest.mark.skipif(not shutil.which("node"), reason="需要 Node.js")
def test_ac_archives(tmp_path):
    script = """
    import {readFileSync} from 'node:fs';
    import {fromRows} from './electrolab/ui/studio/presets.mjs';
    import {parseDocument,rowsOf} from './electrolab/ui/studio/graph.mjs';
    for (const [name,rows] of Object.entries(JSON.parse(readFileSync(0,'utf8')))) {
        const doc=parseDocument(JSON.stringify(fromRows(name,rows)));
        console.log(JSON.stringify({doc,rows:rowsOf(doc)}));
    }
    """
    out = subprocess.run(["node", "--input-type=module", "-e", script],
                         input=json.dumps(AC_CASES), encoding="utf-8", capture_output=True,
                         cwd=Path(__file__).resolve().parents[1], check=True)
    assert len(out.stdout.splitlines()) == len(AC_CASES)
    for line in out.stdout.splitlines():
        case = json.loads(line)
        doc = case["doc"]
        assert doc["version"] == 3
        assert case["rows"] == AC_CASES[doc["title"]]
        assert read_document(save_document(doc, tmp_path), tmp_path) == doc
