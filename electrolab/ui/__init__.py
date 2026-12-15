"""加载本地 SVG 编辑器，不依赖外部资源或前端构建服务。"""

from pathlib import Path
import re

import streamlit as st

from .. import __version__
from ..ac_circuits import AC_CASES
from ..circuits import CASE_ROWS
from ..solver import CircuitError
from ..transformer_lab import experiment
from .icons import icon, icons

ROOT = Path(__file__).parent
STUDIO = ROOT / "studio"


def _script():
    """按依赖顺序内联同目录的静态 ES 模块，保留组件的默认入口。"""
    modules = ("graph", "presets", "routing", "labels", "render", "canvas", "scope", "transformer", "app")
    sources = []
    for name in modules:
        src = (STUDIO / f"{name}.mjs").read_text(encoding="utf-8")
        src = re.sub(r'^import \{[^\n]*\} from "\./\w+\.mjs";$', "", src, flags=re.MULTILINE)
        sources.append(re.sub(r"^export (?!default )", "", src, flags=re.MULTILINE))
    return "\n".join(sources)


_studio = st.components.v2.component(
    "electrolab_studio",
    html=icons((STUDIO / "studio.html").read_text(encoding="utf-8").replace("{{version}}", __version__)),
    css=(ROOT / "common.css").read_text(encoding="utf-8") + (STUDIO / "studio.css").read_text(encoding="utf-8")
        + (STUDIO / "transformer.css").read_text(encoding="utf-8"),
    js=_script(),
)


def studio(answer, reply):
    request = st.session_state.get("studio", {}).get("transform")
    lab = None
    if isinstance(request, dict):
        try:
            lab = experiment(request.get("values"))
        except CircuitError as exc:
            lab = {"error": str(exc)}
        lab["token"] = request.get("token")
    _studio(
        key="studio",
        data={"lab": lab, "saveToken": st.session_state.save_token,
              "startLab": st.query_params.get("lab") == "transformer",
              "cases": CASE_ROWS, "acCases": AC_CASES, "answer": answer, "reply": reply,
              "symbols": {k: icon(k) for k in ("V", "R", "AC", "L", "C", "trash")}},
        on_request_change=lambda: None, on_transform_change=lambda: None,
    )
