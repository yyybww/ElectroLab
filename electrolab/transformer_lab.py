"""变压器实验的参数、扫描和示波器信号。每个采样点独立求解。"""
import math

from .circuits import scalar
from .solver import CircuitError
from .transformer import (FREQUENCY, MAX_PARAMETER, MIN_PARAMETER, Transformer,
                          check_number, solve_transformer)


def _beta_range(t, direction):
    """负载 Z=q·direction。高端电压解满足 q + Re(z) > 0，此时 β 随 q 递减。"""
    factors = [abs(c) for c in (direction.real, direction.imag) if c]
    q_min = MIN_PARAMETER / min(factors)
    q_max = MAX_PARAMETER / max(factors)
    z = t.zout * direction.conjugate()
    scaled = 100 * abs(t.voltage * t.transfer / t.a) / t.rated_current
    # β(%) = 100 |U20| / (I2N |q+z|)。零分量不参与阻抗范围限制。
    low = max(1e-9, scaled / abs(q_max + z)) if q_max + z.real > 0 else math.inf
    boundary = complex(max(0, q_min + z.real), z.imag)
    high = min(150, scaled / abs(boundary)) if boundary else 150
    if q_min > q_max or low > high or (low == high and q_min + z.real <= 0 and high < 150):
        return None, "当前负载率没有可用的非零区间，请调整额定电流、匝比或功率因数，或填 0% 选择空载。"
    hint = (f"当前参数下，非零负载率范围约为 {low:.8g}% 至 {high:.8g}%。"
            "边界附近请向区间内调整，填 0% 可选择空载。")
    return (low, high), hint


def _at_current(t, direction, beta):
    """给定功率因数与实际负载率，求高端电压解，再用原电路复算。"""
    if not beta:
        return None
    current = beta * t.rated_current
    # 以 U₂ 为相位参考，|U₂ + Zout I₂|² = |U₂₀|²
    drop = t.zout * current * direction.conjugate()
    square = abs(t.voltage * t.transfer / t.a)**2 - drop.imag**2
    if square <= 0 or (u := math.sqrt(square) - drop.real) <= 0:
        raise CircuitError("该负载率下没有可用的正端电压解，请降低负载率或额定电流。")
    return direction * (u / current)


def _point(x, r):
    return dict(x=x, u1=r.u1, u2=abs(r.u2), i1=abs(r.i1), i2=abs(r.i2),
                p1=r.s1.real, p2=r.s2.real, copper=r.copper, iron=r.iron,
                eta=None if r.efficiency is None else 100*r.efficiency)


def _phasor(z):
    return dict(re=z.real, im=z.imag)


def experiment(values):
    if not isinstance(values, dict):
        raise CircuitError("实验参数格式无效。")
    mode, model = values.get("mode"), values.get("model")
    if mode not in ("ratio", "open", "short", "load", "eff") or model not in ("ideal", "real"):
        raise CircuitError("请选择有效的实验与模型。")

    def num(name):
        return scalar(values.get(name), name)

    def turns(name):
        x = num(name)
        if not x.is_integer():
            raise CircuitError("匝数必须为整数。")
        return int(x)

    params = {} if model == "ideal" else {k: num(k) for k in ("r1", "x1", "r2", "x2", "rc", "xm")}
    t = Transformer(turns("n1"), turns("n2"), num("voltage"), num("rated"),
                    ideal=model == "ideal", **params)
    kind = values.get("kind")
    if mode in ("ratio", "load", "eff") and kind not in ("R", "RL", "RC"):
        raise CircuitError("请选择电阻性、感性或容性负载。")
    sign = 1 if kind == "RL" else -1
    load = None
    if mode in ("ratio", "load"):
        resistance = num("R")
        reactance = 0 if kind == "R" else num("X")
        check_number("负载电阻", resistance, zero=kind != "R")
        check_number("感抗或容抗幅值", reactance, zero=kind == "R")
        load = complex(resistance, sign*reactance)

    beta_hint = ""
    u = t.voltage
    limit = None
    axis, selected = "一次电压 U₁ / V", u
    if mode == "short":
        limit = t.short_limit
        level = num("level")
        if not 0 < level <= 100:
            raise CircuitError("低压试验档位应大于 0 且不超过 100%。")
        u = selected = limit * (level/100)
        if not u:
            raise CircuitError("低压试验档位换算后的电压过小，无法可靠表示。")
        load = 0
    elif mode == "load":
        axis, selected = "负载导纳 / 设定导纳（%）", 100
    elif mode == "eff":
        pf = 1 if kind == "R" else num("pf")
        if not 0 <= pf <= 1 or (kind != "R" and pf == 1):
            raise CircuitError("感性或容性负载的功率因数应在 0 至 1 之间，不含 1。")
        direction = complex(pf, sign*math.sqrt(1-pf*pf))
        axis, selected = "负载率 β / %", num("beta")
        bounds, beta_hint = _beta_range(t, direction)
        if selected != 0 and not 1e-9 <= selected <= 150:
            raise CircuitError("负载率可填 0% 或 10⁻⁹% 至 150% 之间的值。" + beta_hint)
        if selected and bounds is None:
            raise CircuitError(beta_hint)
        try:
            load = _at_current(t, direction, selected/100)
        except CircuitError as exc:
            raise CircuitError("负载率过高，无法得到正端电压，请调低负载率。" + beta_hint) from exc
        if load is not None:
            for name, component in (("电阻", load.real), ("电抗", abs(load.imag))):
                if component and not MIN_PARAMETER <= component <= MAX_PARAMETER:
                    action = "调高" if component > MAX_PARAMETER else "调低"
                    raise CircuitError(f"负载率 {selected:.8g}% 对应的{name}幅值为 {component:.8g} Ω，"
                                       f"超出允许范围，请{action}负载率。" + beta_hint)

    try:
        r = solve_transformer(t, load, voltage=u)
    except CircuitError as exc:
        if mode != "eff":
            raise
        raise CircuitError(f"负载率 {selected:.8g}% 未通过模型校验。{exc}{beta_hint}") from exc
    if mode == "eff" and abs(abs(r.i2)/t.rated_current - selected/100) > 1e-8:
        raise CircuitError("工作点负载率复算超出误差范围。" + beta_hint)
    samples = []
    warning = ""
    for k in range(61):
        try:
            if mode == "eff":
                x = k*2.5
                if k and bounds is None:
                    warning = beta_hint
                    break
                if k and x < bounds[0]:
                    # 不把空载点与隔着不可计算区间的首个非零点连线。
                    samples.clear()
                    warning = "已跳过小于可计算下限的轻载采样点。"
                    continue
                if k and x > bounds[1]:
                    warning = f"曲线在 {x:.5g}% 处停止。" + beta_hint
                    break
                z = _at_current(t, direction, x/100)
                point = solve_transformer(t, z)
                if abs(abs(point.i2)/t.rated_current - x/100) > 1e-8:
                    raise CircuitError("负载率复算超出误差范围。")
            elif mode == "load":
                x = k*2.5
                point = solve_transformer(t, load/(x/100) if k else None)
            else:
                if not k:
                    continue
                x = (limit or u) * (k/60)
                point = solve_transformer(t, load, voltage=x)
            samples.append(_point(x, point))
        except CircuitError as exc:
            warning = f"曲线在 {x:.5g} 处停止。{exc}"
            break

    signals = [dict(name=name, unit=unit, kind="current" if unit == "A" else "node", **_phasor(z))
               for name, unit, z in (("一次 U₁", "V", u), ("二次 U₂", "V", r.u2),
                                     ("一次 I₁", "A", r.i1), ("二次 I₂", "A", r.i2),
                                     ("励磁 I₀", "A", r.im), ("内部 E₁", "V", r.e1))]
    return dict(ac=True, frequency=FREQUENCY, signals=signals, axis=axis, samples=samples,
                warning=warning, beta_hint=beta_hint, limit=limit, a=t.a, point=_point(selected, r),
                beta=100*abs(r.i2)/t.rated_current, ratioU=r.voltage_ratio, ratioI=r.current_ratio,
                regulation=None if r.regulation is None else r.regulation*100,
                u20=abs(r.open_voltage), q1=r.s1.imag, q2=r.s2.imag, balance=r.balance,
                z=None if load is None else _phasor(load),
                reflected=None if load is None else _phasor(r.load_primary))
