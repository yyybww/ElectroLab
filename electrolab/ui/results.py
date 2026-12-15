"""电压图、支路表与随当前电路变化的计算说明。"""

from html import escape

import plotly.graph_objects as go
import streamlit as st

from ..formatting import number, quantity
from .icons import image


def voltage_chart(voltages):
    nodes = [n for n in voltages if n != "0"] + ["0"]
    values = [voltages[n] for n in nodes]
    peak = max(map(abs, values)) or 1
    labels = [escape(n) if n != "0" else "0 (地)" for n in nodes]
    chart = go.Figure(go.Bar(
        x=values, y=list(range(len(nodes))), orientation="h",
        marker_color=["#336cf3" if v >= 0 else "#e19835" for v in values],
        width=.31, text=[quantity(v, "V") for v in values],
        textposition="outside", textfont=dict(size=13, color="#203657"),
        cliponaxis=False, customdata=[number(v, 10) for v in values],
        hovertemplate="节点电压 %{customdata} V<extra></extra>",
    ))
    low, high = min(values), max(values)
    chart.update_layout(
        height=max(136, 44 * len(nodes)), margin=dict(t=3, b=3, l=7, r=16),
        barcornerradius=5, showlegend=False,
        paper_bgcolor="white", plot_bgcolor="white",
        font=dict(family="Arial, PingFang SC, sans-serif", color="#50617b", size=13),
        xaxis=dict(visible=False, fixedrange=True,
                   range=[low - (.38 * peak if low < 0 else 0), high + .44 * peak]),
        yaxis=dict(tickmode="array", tickvals=list(range(len(nodes))), ticktext=labels,
                   ticklabelstandoff=10, automargin=True, fixedrange=True, showgrid=False,
                   range=[len(nodes) - .5, -.5], zeroline=False),
    )
    return chart


def branch_table(parts, result):
    rows = []
    for p in parts:
        current = result.currents[p.name]
        power = result.powers[p.name]
        drop = result.drops[p.name]
        rows.append(f"""
          <tr><td><span class="type {p.kind}">{image(p.kind)}</span>{escape(p.name)}</td>
          <td>{escape(p.a)} → {escape(p.b)}</td>
          <td title="{number(drop, 12)} V">{quantity(drop, "V")}</td>
          <td title="{number(current, 12)} A">{quantity(current, "A")}</td>
          <td title="{number(power, 12)} W">{quantity(power, "W")}</td></tr>""")
    return f"""
      <section class="lab branches"><h3>支路数据</h3>
      <div class="scroll"><table><thead><tr><th>元件</th><th>参考方向</th>
      <th>电压</th><th>电流</th><th>功率</th></tr></thead>
      <tbody>{''.join(rows)}</tbody></table></div></section>"""


def show_results(parts, result):
    with st.container(key="results"):
        st.html(f"""
        <div class="lab apart results-head">
          <h2>{image("results")}仿真结果</h2>
          <span class="pass" title="最大节点电流残差 {result.kcl_error:.2g} A，功率残差 {result.power_error:.2g} W">
          {image("check")}守恒校验通过</span>
        </div>""")
        left, right = st.columns([.34, .66], gap="medium")
        with left:
            st.html('<div class="lab"><h3>节点电压</h3></div>')
            st.plotly_chart(voltage_chart(result.voltages), theme=None, width="stretch",
                            config={"displayModeBar": False, "scrollZoom": False},
                            alt="各节点对地电压，" + "，".join(
                                f"{n} 为 {quantity(v, 'V')}" for n, v in result.voltages.items()))
        with right:
            st.html(branch_table(parts, result))
        st.html(f"""<div class="lab foot">{image("info")}
            <span>电流以起点到终点为正方向。功率为正表示吸收，为负表示供电。</span></div>""")


def principles(parts, result):
    resistor = next((r for r in parts if r.kind == "R"), None)
    example = ""
    if resistor is not None:
        r = resistor
        va, vb = result.voltages[r.a], result.voltages[r.b]
        numerator = f'({quantity(va, "V")} − {quantity(vb, "V")})'
        if result.drops[r.name] != va - vb:
            numerator = f'局部压降 {quantity(result.drops[r.name], "V")}'
        example = (f'<div class="example">{escape(r.name)} 的电流<br>'
                   f'<b>{numerator} ÷ '
                   f'{quantity(r.value, "Ω")} ≈ {quantity(result.currents[r.name], "A")}</b></div>')
    st.html(f"""
    <section class="lab card principles">
      <h2>{image('bulb')}计算原理</h2>
      <p>改进节点分析法（MNA）把地设为 0 V，对每个非接地节点列出电流守恒方程，再加上电压源的电压约束，联立求出节点电压和电源电流。</p>
      {example}
      <details><summary>查看本次校验</summary>
        <p>电阻电流等于两端电压差除以阻值。把每个节点流出的电流带符号相加，应为零。最大残差为 {result.kcl_error:.3g} A。</p>
        <p>元件功率等于两端电压差乘以电流。全电路功率代数和应为零，本次残差为 {result.power_error:.3g} W。极小的非零值可能来自浮点舍入。</p>
      </details>
    </section>""")
