"""Streamlit 自定义控件。表格提交整份草稿，计算只发生在 Python 端。"""

from pathlib import Path

import streamlit as st

from ..circuits import CASE_ROWS
from .icons import icon, icons

ROOT = Path(__file__).parent


def _component(name):
    return st.components.v2.component(
        "electrolab_" + name,
        html=icons((ROOT / f"{name}.html").read_text()),
        css=(ROOT / "common.css").read_text() + (ROOT / f"{name}.css").read_text(),
        js=(ROOT / f"{name}.js").read_text(),
    )


header = _component("header")
diagram = _component("diagram")
_editor = _component("editor")


def editor():
    first = next(iter(CASE_ROWS))
    initial = st.session_state.get("circuit", {"title": first, "rows": CASE_ROWS[first]})
    state = _editor(
        key="editor",
        data={"cases": CASE_ROWS, "initial": initial, "symbols": {k: icon(k) for k in ("V", "R")}},
        on_netlist_change=lambda: None,
    )
    if state.netlist is not None:
        initial = st.session_state.circuit = state.netlist
    return initial["rows"]
