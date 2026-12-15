"""在原始文本、单位换算和求解三个阶段分别检查下溢。"""
import pytest

from electrolab.ac_circuits import ac_parts, scalar
from electrolab.bridge import evaluate
from electrolab.solver import CircuitError
from electrolab.transformer_lab import experiment


def circuit(mode, value, phase="0", frequency="50"):
    rows = [dict(kind="V" if mode == "dc" else "AC", name="U", a="A", b="0",
                 value=value, phase=phase),
            dict(kind="R", name="R", a="A", b="0", value="1")]
    return evaluate({"circuit": dict(mode=mode, rows=rows, frequency=frequency)})


@pytest.mark.parametrize("mode", ["dc", "ac"])
@pytest.mark.parametrize("value", ["1e-400", "-1e-400", "  +0.0001E-399 "])
def test_nonzero_source_cannot_turn_into_zero(mode, value):
    answer, _, result = circuit(mode, value)
    assert result is None and "非零" in answer["error"] and "过小" in answer["error"]


@pytest.mark.parametrize("mode", ["dc", "ac"])
def test_real_zero_and_solver_underflow(mode):
    for text in ["0", "-0.0", "0e-400", "0.000E+10"]:
        answer, _, result = circuit(mode, text)
        assert "error" not in answer and result.currents["R"] == 0
    assert scalar("1e-200", "U") > 0
    answer, _, result = circuit(mode, "1e-200")
    assert result is None and "结果过小" in answer["error"]


@pytest.mark.parametrize("kind,value", [("L", "1e-322"), ("C", "1e-320")])
def test_si_conversion_underflow(kind, value):
    with pytest.raises(CircuitError, match="X.*单位换算.*过小"):
        ac_parts([dict(kind=kind, name="X", a="A", b="0", value=value)])


@pytest.mark.parametrize("field,text", [("phase", "1e-400"), ("phase", "1e-323"),
                                         ("frequency", "1e-400")])
def test_ac_parameter_underflow(field, text):
    answer, _, result = circuit("ac", "1", **{field: text})
    assert result is None and "过小" in answer["error"]


def test_transformer_nonzero_beta_and_percent():
    values = dict(mode="eff", model="ideal", n1="1000", n2="100", voltage="230",
                  rated="1", kind="R", beta="1e-400")
    with pytest.raises(CircuitError, match="beta.*过小"):
        experiment(values)
    with pytest.raises(CircuitError, match="档位.*过小"):
        experiment(dict(values, model="real", mode="short", r1="45", x1="55",
                        r2=".45", x2=".55", rc="46000", xm="12000", level="1e-323"))
