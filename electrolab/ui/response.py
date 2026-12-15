"""频率响应控制与幅频、相频图。"""
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

from ..circuits import scalar
from ..formatting import quantity
from ..solver import CircuitError
from ..sweep import sweep


def _phase_samples(points, unwrap):
    """仅调整显示。断点同时保留两侧的频率、幅值和相位标记。"""
    angles = [p.phase if p.magnitude else None for p in points]
    offset = 0
    previous = None
    for i, (p, angle) in enumerate(zip(points, angles)):
        if angle is None:
            offset = 0
        elif previous is not None:
            step = angle - previous
            # 相邻两点恰差半周时方向不唯一，孤立的两点也不足以推断跨界趋势。
            neighbor = ((i >= 2 and angles[i-2] is not None) or
                        (i+1 < len(angles) and angles[i+1] is not None))
            if abs(step) >= 180:
                if unwrap and neighbor and abs(step) > 180:
                    offset += -360 if step > 0 else 360
                else:
                    yield None, None, None
                    offset = 0
        yield p.frequency, None if angle is None else angle + offset, p.magnitude
        previous = angle


def response_chart(points, ratio_unit, *, unwrap=False):
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=.08)
    phases = list(_phase_samples(points, unwrap))
    for row, field, label, suffix, color in (
        (1, "db", "幅值", "dB", "#235deb"), (2, "phase", "展开相位" if unwrap else "相位主值", "°", "#008b79")
    ):
        data = phases if field == "phase" else [(p.frequency, p.db, p.magnitude) for p in points]
        x, y, magnitude = zip(*data)
        fig.add_trace(go.Scatter(
            x=x, y=y, connectgaps=False,
            name=label, mode="lines+markers", line=dict(color=color, width=2.3),
            marker=dict(size=3), customdata=magnitude,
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
                unwrap = st.checkbox("展开相位（按相邻点最短角差估计）", key="unwrap_phase")
                st.plotly_chart(response_chart(points, unit, unwrap=unwrap), key="bode",
                                config={"displaylogo": False, "scrollZoom": False})
                st.caption("主值在 ±180° 跨界处断线。展开相位假定相邻真实相位变化小于 180°。"
                           "零幅值处无相位，之后重新起算。相差恰好 180° 时断线。"
                           "采样过疏可能漏掉整周或窄峰，请缩小频段或增加频点复核。")
            else:
                st.info("选定信号在全部频点均为零，无有限分贝值或相位。")
