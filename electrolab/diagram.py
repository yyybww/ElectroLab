"""根据接线生成 SVG。简单串并联按回路画，任意网络可用节点母线表示。"""

from html import escape

from .formatting import quantity
from .solver import Component, Solution


def _label(text, x, y, style="name", align="middle"):
    length = ' textLength="78" lengthAdjust="spacingAndGlyphs"' if len(str(text)) > 9 else ""
    return (f'<text class="{style}" x="{x}" y="{y}" text-anchor="{align}"'
            f'{length}>{escape(str(text))}</text>')


def _wire(x1, y1, x2, y2):
    return f'<path class="wire" d="M{x1} {y1}L{x2} {y2}"/>'


def _dot(x, y):
    return f'<circle class="dot" cx="{x}" cy="{y}" r="5"/>'


def _tag(node, result, x, y):
    voltage = quantity(result.voltages[node], "V")
    return (f'<g transform="translate({x} {y})">'
            + _label(node, 0, 0, "node")
            + '<g class="reading">'
            + _label(voltage, 0, 20, "voltage")
            + '</g></g>')


def _ground(x, y):
    return (f'<g transform="translate({x} {y})"><path class="wire" '
            'd="M0 0v17M-15 17h30M-10 23h20M-5 29h10"/>'
            + _label("0", 25, 26, "ground") + '</g>')


def _part(p, x, y, *, horizontal=False, reverse=False, left=False):
    """以元件中心为原点。电压源标注表格起点为正参考端。"""
    unit = "V" if p.kind == "V" else "Ω"
    value = quantity(p.value, unit)
    sign = -1 if reverse else 1
    if p.kind == "V":
        symbol = ('<circle class="source" r="27"/>'
                  '<path class="pole" d="M-6 -11h12M-6 11h12'
                  f'M0 {-11 * sign - 6}v12"/>')
    else:
        rotate = ' transform="rotate(-90)"' if horizontal else ""
        symbol = (f'<path class="resistor"{rotate} '
                  'd="M0 -36V-30L-11 -25L11 -15L-11 -5L11 5L-11 15L11 25L0 30V36"/>')
    if horizontal:
        labels = _label(p.name, 0, -24) + _label(value, 0, 37, "value")
    else:
        offset = 44 if p.kind == "V" else 29
        align = "end" if left else "start"
        pos = -offset if left else offset
        labels = _label(p.name, pos, -3, "name", align) + _label(value, pos, 19, "value", align)
    return (f'<g class="part" transform="translate({x} {y})">'
            f'<title>{escape(p.name)}　{escape(p.a)} → {escape(p.b)}　{value}</title>'
            f'{symbol}{labels}</g>')


def _arrow(x, y, current, horizontal=False):
    if not current:
        return ""
    angle = (0 if horizontal else 90) + (180 if current < 0 else 0)
    return (f'<path class="flow" transform="translate({x} {y}) rotate({angle})" '
            'd="M-7 -6L7 0L-7 6Z"/>')


def _simple_layout(parts, result):
    """识别一只接地电源、任意串联干路和若干并联负载，忽略输入顺序和参考方向。"""
    sources = [p for p in parts if p.kind == "V"]
    if len(sources) != 1 or "0" not in (sources[0].a, sources[0].b):
        return None
    source = sources[0]
    first = source.b if source.a == "0" else source.a
    remaining = [p for p in parts if p.kind == "R"]
    # 长节点名用母线图排列，避免和电阻标注重叠。
    if not remaining or any(len(n) > 4 for n in result.voltages):
        return None
    nodes, chain = [first], []
    while True:
        tail = nodes[-1]
        candidates = [p for p in remaining if tail in (p.a, p.b)]
        if len(candidates) == len(remaining) and all("0" in (p.a, p.b) for p in candidates):
            break
        if len(candidates) != 1 or "0" in (candidates[0].a, candidates[0].b):
            return None
        p = candidates[0]
        chain.append(p)
        remaining.remove(p)
        nodes.append(p.b if p.a == tail else p.a)
    if not remaining:
        return None
    return source, nodes, chain, remaining


def _loop(layout, result):
    source, nodes, chain, loads = layout
    top, bottom, mid = 78, 258, 168
    start = 139
    step = 195 if len(chain) + len(loads) > 2 else 240
    span = max(1, len(chain)) * step
    if not chain and len(loads) == 1:
        span = 382
    end = start + span + (len(loads) - 1) * step
    svg = [_wire(start, top, start, mid - 27), _wire(start, mid + 27, start, bottom),
           _part(source, start, mid, reverse=source.a == "0", left=True),
           _wire(start, bottom, end, bottom),
           _dot(start, top), _tag(nodes[0], result, start, top - 38)]
    if not chain:
        svg.append(_wire(start, top, end, top))
    for i, p in enumerate(chain):
        x = start + i * step
        center = x + step / 2
        flow = result.currents[p.name] * (1 if p.a == nodes[i] else -1)
        svg.extend([_wire(x, top, center - 36, top), _part(p, center, top, horizontal=True),
                    _wire(center + 36, top, x + step, top),
                    _arrow(x + (center - 36 - x) / 2, top, flow, True),
                    _dot(x + step, top), _tag(nodes[i+1], result, x + step, top - 38)])
    if chain and len(loads) > 1:
        svg.append(_wire(start + span, top, end, top))
    for i, p in enumerate(loads):
        x = start + span + i * step
        flow = result.currents[p.name] * (1 if p.a != "0" else -1)
        svg.extend([_wire(x, top, x, mid - 36), _part(p, x, mid),
                    _wire(x, mid + 36, x, bottom), _arrow(x, top + 26, flow)])
        if (not chain or i > 0) and x < end:
            svg.append(_dot(x, top))
        if x < end:
            svg.append(_dot(x, bottom))
    ground = start + span if len(loads) > 1 else (start + end) / 2
    if len(loads) == 1:
        svg.append(_dot(ground, bottom))
    svg.append(_ground(ground, bottom))
    return end + 145, 323, svg


def _bridge(parts, result):
    """由四节点之间的连接识别电桥，横向画跨接电阻，便于比较中点电位。"""
    sources = [p for p in parts if p.kind == "V"]
    if len(sources) != 1 or len(parts) != 6 or len(result.voltages) != 4:
        return None
    v = sources[0]
    if "0" not in (v.a, v.b) or any(len(n) > 4 for n in result.voltages):
        return None
    high = v.b if v.a == "0" else v.a
    left, right = [n for n in result.voltages if n not in (high, "0")]
    links = {frozenset((p.a, p.b)): p for p in parts}
    if len(links) != 6:
        return None  # 四节点间六种不同的连接缺一不可。

    start, x1, x2 = 132, 328, 590
    top, mid, low = 68, 220, 372
    svg = [_wire(start, top, x2, top), _wire(start, low, x2, low),
           _wire(start, top, start, mid - 27), _wire(start, mid + 27, start, low),
           _part(v, start, mid, reverse=v.a == "0", left=True),
           _tag(high, result, start, top - 37), _dot(start, top),
           _dot(x1, top), _dot(x1, low), _ground(x1, low)]
    for x, node, offset in [(x1, left, -51), (x2, right, 51)]:
        svg.extend([_dot(x, mid), _tag(node, result, x + offset, mid - 4)])
        for y, a, b in ((top, high, node), (mid, node, "0")):
            p = links[frozenset((a, b))]
            current = result.currents[p.name] * (1 if p.a == a else -1)
            svg.extend([_wire(x, y, x, y + 40), _part(p, x, y + 76),
                        _wire(x, y + 112, x, y + 152), _arrow(x, y + 20, current)])
    p = links[frozenset((left, right))]
    current = result.currents[p.name] * (1 if p.a == left else -1)
    center = (x1 + x2) / 2
    svg.extend([_wire(x1, mid, center - 36, mid), _part(p, center, mid, horizontal=True),
                _wire(center + 36, mid, x2, mid), _arrow(x1 + 44, mid, current, True)])
    return 735, 426, svg


def _buses(parts, result):
    """每个节点对应一条水平母线，每列一个支路。跨线留白，仅实心点导通。"""
    nodes = [n for n in result.voltages if n != "0"] + ["0"]
    ys = {n: 43 + 142 * i for i, n in enumerate(nodes)}
    width = 154 + len(parts) * 145
    svg = []
    for n in nodes:
        y = ys[n]
        svg.extend([_wire(117, y, width - 46, y), _tag(n, result, 61, y - 3)])
    svg.append(_ground(129, ys["0"]))
    for i, p in enumerate(parts):
        x = 172 + i * 145
        top, bottom = sorted([ys[p.a], ys[p.b]])
        for y in ys.values():
            if top < y < bottom:
                svg.append(f'<circle class="cross" cx="{x}" cy="{y}" r="7"/>')
        radius = 27 if p.kind == "V" else 36
        mid = top + 71
        svg.extend([_wire(x, top, x, mid - radius), _wire(x, mid + radius, x, bottom),
                    _part(p, x, mid, reverse=ys[p.a] != top),
                    _dot(x, top), _dot(x, bottom),
                    _arrow(x, top + 17, result.currents[p.name] * (1 if ys[p.a] == top else -1))])
    return width, ys["0"] + 55, svg


def schematic(parts: list[Component], result: Solution) -> str:
    layout = _simple_layout(parts, result)
    drawing = _loop(layout, result) if layout else _bridge(parts, result)
    desc = "电路回路图" if layout else "电桥电路图"
    if drawing is None:
        drawing = _buses(parts, result)
        desc = "节点母线图，交叉处仅实心点连接"
    width, height, svg = drawing
    return (f'<svg role="img" aria-label="{desc}" viewBox="0 0 {width} {height}" '
            f'xmlns="http://www.w3.org/2000/svg">{"".join(svg)}</svg>')
