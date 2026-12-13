"""ElectroLab 自绘线性图标。32 单位网格，随项目按 MIT 许可。"""

from base64 import b64encode
from re import sub


def _line(d):
    return f'<path d="{d}"/>'


def _ring(x, y, radius):
    return f'<circle cx="{x}" cy="{y}" r="{radius}"/>'


def _box(x, y, w, h, radius=2):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}"/>'


# 电路元件与示波器标记
PATHS = {
    "mark": _line("M2 18H7L10 11L14 26L19 5L23 21L26 15H30"),
    "AC": _ring(16, 16, 12) + _line("M8 16C13 1 19 31 24 16"),
    "V": _ring(16, 16, 12) + _line("M12 11H20M16 7V15M12 22H20"),
    "R": _line("M2 16H6L8 9L12 23L16 9L20 23L24 9L26 16H30"),
    "L": _line("M2 20H4C4 7 12 7 12 20C12 7 20 7 20 20C20 7 28 7 28 20H30"),
    "C": _line("M2 16H12M12 6V26M20 6V26M20 16H30"),
    "G": _line("M16 4V16M4 16H28M8 22H24M13 28H19"),
    "network": _ring(7, 8, 3) + _ring(25, 24, 3) + _ring(7, 24, 3)
               + _line("M7 11V21M10 8H22Q25 8 25 11V21M10 24H22"),
    "wire": _ring(6, 23, 3) + _ring(26, 9, 3) + _line("M9 23H16V9H23"),
    # 文件与数据
    "file": _line("M6 3H18L26 11V29H6ZM18 3V11H26M11 20H21M16 15V25"),
    "folder": _line("M4 25V6H13L17 10H27V13M4 25L8 15H29L25 26H4Z"),
    "save": _line("M4 4H21L28 11V28H4ZM10 4V12H20V4M10 28V19H22V28M17 8V9"),
    "download": _line("M16 3V21M9 14L16 21L23 14M4 21V27H28V21"),
    "json": _line("M11 4Q8 4 8 8V12L4 16L8 20V24Q8 28 11 28"
                  "M21 4Q24 4 24 8V12L28 16L24 20V24Q24 28 21 28")
            + _ring(16, 12, 0.8) + _ring(16, 20, 0.8),
    "grid": "".join(_box(x, y, 9, 9) for y in (4, 19) for x in (4, 19)),
    "table": _box(3, 5, 26, 22, 3) + _line("M3 12H29M3 19H29M12 12V27"),
    "grip": "".join(_ring(x, y, 1) for y in (7, 16, 25) for x in (12, 20)),
    # 交互与视图
    "cursor": _line("M5 4L28 15L18 18L15 28ZM18 18L26 26"),
    "hand": _line("M10 17V7C10 4 14 4 14 7V15V5C14 2 18 2 18 5V15V7"
                  "C18 4 22 4 22 7V16V11C22 8 26 8 26 11V20Q26 29 18 29"
                  "Q12 29 9 25L4 17Q3 13 7 14Z"),
    "edit": _line("M5 25L7 18L22 3L28 9L13 24ZM18 7L24 13M17 28H28"),
    "undo": _line("M12 5L4 13L12 21M5 13H20Q28 13 28 21V26"),
    "redo": _line("M20 5L28 13L20 21M27 13H12Q4 13 4 21V26"),
    "rotate": _line("M26 12A11 11 0 1 0 26 21M26 4V12H18") + _ring(16, 16, 2),
    "copy": _box(11, 11, 17, 17, 3) + _line("M7 21H4V4H21V7M16 17H23M16 22H20"),
    "magnet": _line("M5 5H12V17A4 4 0 0 0 20 17V5H27V17A11 11 0 0 1 5 17ZM5 11H12M20 11H27"),
    "full": _line("M4 12V4H12M20 4H28V12M28 20V28H20M12 28H4V20M5 5L11 11M21 21L27 27"),
    "fit": _box(4, 6, 24, 20, 3) + _box(10, 12, 12, 8, 1),
    "sliders": _line("M4 9H9M15 9H28M4 23H17M23 23H28") + _ring(12, 9, 3) + _ring(20, 23, 3),
    "reset": _line("M5 13A11 11 0 1 1 6 22M5 5V13H13M16 10V17L21 20"),
    "down": _line("M7 12L16 21L25 12"),
    "trash": _line("M4 8H28M12 8V4H20V8M7 8L9 28H23L25 8M13 14L14 22M19 14L18 22"),
    "plus": _line("M5 16H27M16 5V27"),
    "minus": _line("M5 16H27"),
    "close": _line("M7 7L25 25M7 25L25 7"),
    "play": '<polygon points="8,5 27,16 8,27" fill="currentColor"/>',
    # 结果与帮助
    "info": _ring(16, 16, 12) + _line("M13 15H16V23M13 23H19") + _ring(16, 9, 0.8),
    "results": _line("M4 4V27H29M10 22V16M17 22V7M24 22V12"),
    "check": _ring(16, 16, 12) + _line("M9 16L14 21L23 11"),
    "book": _line("M3 6Q10 4 16 9Q22 4 29 6V25Q21 23 16 28Q11 23 3 25ZM16 9V28M8 12L11 13"),
    "bulb": _line("M12 22C12 18 7 17 7 12A9 9 0 0 1 25 12C25 17 20 18 20 22Z"
                  "M13 26H19M15 29H17M16 22V15L12 11M16 15L20 11"),
}


def icon(name):
    return f'<svg class="icon" viewBox="0 0 32 32" aria-hidden="true" style="stroke-width:2.4">{PATHS[name]}</svg>'


def icons(template):
    return sub(r"\{\{(\w+)\}\}", lambda match: icon(match[1]), template)


def image(name):
    """st.html 会移除行内 SVG，这里只嵌入内置图标。"""
    color = {"R": "#bc6a0f", "info": "#66778f", "check": "#008566"}.get(name, "#235deb")
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32" '
           f'fill="none" stroke="{color}" stroke-width="2.4" stroke-linecap="round" '
           f'stroke-linejoin="round">{PATHS[name]}</svg>')
    uri = b64encode(svg.encode()).decode()
    return f'<img class="icon" alt="" src="data:image/svg+xml;base64,{uri}">'


FAVICON = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">'
           '<rect width="32" height="32" rx="8" fill="#235deb"/>'
           '<g stroke="white" stroke-width="2.4" stroke-linejoin="round" fill="none">'
           + PATHS["mark"] + '</g></svg>')
