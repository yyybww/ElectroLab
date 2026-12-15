"""频率响应控制与幅频、相频图。"""
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

from ..circuits import scalar
from ..formatting import quantity
from ..solver import CircuitError
from ..sweep import sweep


def response_chart(points, ratio_unit):
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=.08)
    for row, field, label, suffix, color in (
        (1, "db", "幅值", "dB", "#235deb"), (2, "phase", "相位", "°", "#008b79")
    ):
        fig.add_trace(go.Scatter(
            x=[p.frequency for p in points], y=[getattr(p, field) for p in points],
            name=label, mode="lines+markers", line=dict(color=color, width=2.3),
            marker=dict(size=3), customdata=[p.magnitude for p in points],
            hovertemplate="%{x:.6g} Hz<br>%{y:.4f} "+suffix+
                          "<br>|H| = %{customdata:.5g} "+ratio_unit+"<extra></extra>",
        ), row=row, col=1)
        fig.update_yaxes(title_text=label+" / "+suffix, row=row, col=1,
                         gridcolor="#e9eff7", zerolinecolor="#c7d7eb")
    fig.update_xaxes(type="log", gridcolor="#e9eff7", tickformat="~s")
    fig.update_xaxes(title_text="频率 / Hz", row=2, col=1)
    fig.update_layout(height=450, showlegend=False, plot_bgcolor="white", hovermode="x",
                      margin=dict(l=14,r=24,t=12,b=10), font=dict(color="#47617c"))
    return fig


def show_response(parts, result, token):
    sources = [p.name for p in parts if p.kind == "AC"]
    choices = {("node", n): "节点电压 · "+n for n in result.voltages if n != "0"}
    choices.update({("drop", p.name): "元件电压 · "+p.name for p in parts})
    choices.update({("current", p.name): "支路电流 · "+p.name for p in parts})
    keys = list(choices)
    default = ("node", "B") if ("node", "B") in choices else ("current", sources[0])
    with st.container(key="response"):
        st.html('<div class="lab"><h2>频率响应</h2></div>')
        with st.form("sweep"):
            ref, out, lo, hi, size = st.columns([1, 1.7, 1, 1, .9])
            source = ref.selectbox("参考电源", sources)
            target = out.selectbox("测量信号", keys, index=keys.index(default), format_func=choices.get)
            start = lo.text_input("起始 / Hz", value="10", max_chars=40)
            stop = hi.text_input("终止 / Hz", value="100000", max_chars=40)
            count = size.selectbox("频点数", [121, 241, 481])
            submit = st.form_submit_button("开始扫频", type="primary")
        st.caption("固定各电源的有效值和初相，按对数频率重新求解。H = 测量相量 / 参考源电压，幅值为 20 log₁₀ |H|。电压比以 1 V/V 为基准，电流比以 1 A/V 为基准。")
        if submit:
            st.session_state.pop("response_data", None)
            try:
                with st.spinner("正在逐点求解…"):
                    points = sweep(parts, source, target, scalar(start, "起始频率"),
                                   scalar(stop, "终止频率"), count)
                st.session_state.response_data = (token, points, source, target)
            except CircuitError as exc:
                st.warning(str(exc))
        saved = st.session_state.get("response_data")
        if saved and saved[0] == token:
            _, points, source, target = saved
            unit = "A/V" if target[0] == "current" else "V/V"
            peak = max(points, key=lambda p: p.magnitude)
            st.text(f"{choices[target]} / {source}   ·   {len(points)} 点   ·   "
                    f"采样最大值 {peak.magnitude:.5g} {unit} @ {quantity(peak.frequency, 'Hz')}")
            if peak.magnitude:
                st.plotly_chart(response_chart(points, unit), key="bode",
                                config={"displaylogo": False, "scrollZoom": False})
                st.caption("悬停读取频点，框选放大，双击复位。相位取主值，零幅值处不绘制 dB 和相角。采样极值受频点间距影响。")
            else:
                st.info("选定信号在全部频点均为零，无有限分贝值或相位。")
