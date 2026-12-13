"""ElectroLab 的 Streamlit 入口。"""

from html import escape

import streamlit as st

from electrolab.circuits import read_rows
from electrolab.diagram import schematic
from electrolab.solver import CircuitError, solve
from electrolab.ui import ROOT, diagram, editor, header
from electrolab.ui.icons import FAVICON, image
from electrolab.ui.results import principles, show_results

st.set_page_config(page_title="ElectroLab · 电气实验室", page_icon=FAVICON, layout="wide")
st.html(f'<style>{(ROOT / "common.css").read_text()}\n{(ROOT / "page.css").read_text()}</style>')
header(key="header")
with st.container(key="workspace"):
    settings, display = st.columns([.31, .69])
    with settings:
        rows = editor()
    try:
        parts = read_rows(rows)
        result = solve(parts)
    except CircuitError as error:
        with display:
            st.html(f"""
            <section class="lab warning" role="alert">
              <h2>{image("info")}请检查电路</h2>
              <p>{escape(str(error))}</p>
              <p>修改元件表后点击「运行仿真」，或点击「重置」恢复当前案例。</p>
            </section>""")
    else:
        with display:
            diagram(key="diagram", data={"svg": schematic(parts, result)})
            show_results(parts, result)
        with settings:
            principles(parts, result)
