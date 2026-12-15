"""交流相量与复功率读数。"""
import cmath
import math
from html import escape

import streamlit as st

from ..ac import angle
from ..formatting import quantity


def polar(z, unit):
    return quantity(abs(z), unit) + (f" ∠ {angle(z):.2f}°" if z else " ∠ —")


def show_ac(parts, result):
    hidden = result.uncertain_signals
    nodes = "　 · 　".join(
        f"{escape(k)}　" + ("精度不足" if ("node", k) in hidden else polar(z, "V"))
        for k, z in result.voltages.items() if k != "0")
    status = ('<strong>端口精度不足</strong>' if result.uncertain_source
              else '<span class="pass">守恒校验通过</span>')
    sources = [p for p in parts if p.kind == "AC"]
    port = ""
    if len(sources) == 1:
        source = sources[0].name
        delivered = -result.currents[source]
        if source in result.open_branches:
            port = "<p>负载输入阻抗　开路（∞）。电源两端没有返回路径，电流为零，相角无定义。</p>"
        elif not result.drops[source]:
            port = "<p>负载输入阻抗　未定义。电源电压为零，无法用电压与电流的比值测量。</p>"
        elif result.uncertain_source or not delivered:
            port = "<p>负载输入阻抗　精度不足。端口电流相互抵消或未通过两端复核，无法确定阻抗及电流相角。</p>"
        else:
            zin = result.drops[source] / delivered
            # 复数相除可能给纯电抗带来末位负实部。仅修正显示，保留原相量。
            if cmath.isfinite(zin) and zin.imag and -8 * math.ulp(abs(zin.imag)) <= zin.real < 0:
                zin = complex(0, zin.imag)
            if not cmath.isfinite(zin) or not zin or zin.real < 0:
                port = "<p>负载输入阻抗　精度不足。比值超出范围或出现不符合无源负载的负实部。</p>"
            else:
                port = (f"<p>负载输入阻抗　Z = U / (−I源) = {polar(zin, 'Ω')}　"
                        f"（{zin.real:.5g} {zin.imag:+.5g}j Ω）</p>")
    rows = []
    for p in parts:
        k = p.name
        z, s = result.impedances.get(k), result.powers[k]
        pf = result.power_factor(k)
        # 理想元件的正交分量仅留计算舍入量时，读数显示为零，守恒仍用原值。
        active = 0 if p.kind in ("L", "C") else s.real
        reactive = 0 if p.kind == "R" else s.imag
        cells = [k, f"{p.a} → {p.b}", polar(z, "Ω") if z is not None else "理想源",
                 polar(result.drops[k], "V"), polar(result.currents[k], "A"),
                 quantity(active, "W"), quantity(reactive, "var"), quantity(abs(s), "VA"),
                 f"{pf:.4f}" if pf is not None else "—"]
        if ("drop", k) in hidden:
            cells[3] = "精度不足"
        if ("current", k) in hidden:
            cells[4:] = ["精度不足", "—", "—", "—", "—"]
        rows.append("<tr>" + "".join(f"<td>{escape(c)}</td>" for c in cells) + "</tr>")
    st.html(f"""
    <section class="lab branches principles">
      <div class="apart"><h2>交流稳态 · {quantity(result.frequency, "Hz")}</h2>
        {status}</div>
      <div class="example"><b>节点有效值与相位</b>　{nodes}</div>
      {port}
      <div class="scroll"><table><thead><tr><th>元件</th><th>参考方向</th><th>复阻抗 Z</th>
      <th>电压 U</th><th>电流 I</th><th>有功 P</th><th>无功 Q</th><th>视在 |S|</th>
      <th>功率因数</th></tr></thead><tbody>{''.join(rows)}</tbody></table></div>
      <p>电压与电流以有效值 ∠ 初相角表示。电流正向为 a → b，电压为 Va − Vb。零幅值的相角无定义。</p>
      <details><summary>计算原理与守恒残差</summary>
      <p>角频率 ω = 2πf。电阻 Z = R，电感 Z = jωL，电容 Z = 1/(jωC)。
      将各支路导纳 1/Z 写入节点方程，加入理想电源的电压约束，联立求解复数电压与电流。</p>
      <p>瞬时值 x(t) = √2 X有效 cos(ωt + φ)。复功率 S = U I* = P + jQ，
      P &gt; 0 表示吸收，Q &gt; 0 表示吸收感性无功，Q &lt; 0 表示容性无功。
      功率因数取 |P|/|S|，视在功率为零时留空。</p>
      <p>一阶 RC 低通取电容电压，截止频率为 1/(2πRC)。一阶 RL 高通取电感电压，
      截止频率为 R/(2πL)。串联或并联 RLC 在 f₀ = 1/(2π√(LC)) 时谐振。
      保持电源电压不变，比较电源电流的峰值和谷值。</p>
      <p>最大节点电流残差 {result.kcl_error:.3g} A　·　复功率总和的模 {result.power_error:.3g} VA</p>
      </details>
    </section>""")
