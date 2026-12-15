"""ElectroLab · 电路编辑与仿真工作台。"""

from html import escape
from uuid import uuid4

import streamlit as st

from electrolab import __version__
from electrolab.bridge import evaluate, receive
from electrolab.ui import ROOT, studio
from electrolab.ui.ac_results import show_ac
from electrolab.ui.icons import FAVICON, image
from electrolab.ui.response import show_response
from electrolab.ui.results import principles, show_results

st.set_page_config(page_title=f"ElectroLab V{__version__} · 电气实验室", page_icon=FAVICON, layout="wide")
st.html(f'<style>{(ROOT / "common.css").read_text(encoding="utf-8")}\n{(ROOT / "page.css").read_text(encoding="utf-8")}</style>')

state = st.session_state
if "save_token" not in state:
    state.save_token = uuid4().hex
receive(state, state.get("studio", {}).get("request"))
answer, parts, result = evaluate(state)
studio(answer, state.get("reply"))

with st.container(key="readout"):
    if result is None:
        st.html(f"""
        <section class="lab warning" role="alert">
          <h2>{image("info")}请检查电路</h2>
          <p>{escape(answer["error"])}</p>
          <p>请修改接线或元件表后点击「运行仿真」。撤销可以恢复修改前的电路。</p>
        </section>""")
    elif answer.get("ac"):
        show_ac(parts, result)
        show_response(parts, result, answer["token"])
    else:
        show_results(parts, result)
        principles(parts, result)
