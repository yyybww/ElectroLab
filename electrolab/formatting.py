"""只在界面显示时换算工程单位，不参与求解。"""

from math import floor, log10


def number(value: float, digits=6) -> str:
    return f"{value:.{digits}g}" if value else "0"


def quantity(value: float, unit: str, digits=5) -> str:
    if not value:
        return f"0 {unit}"
    prefixes = {-12: "p", -9: "n", -6: "μ", -3: "m", 0: "", 3: "k", 6: "M", 9: "G"}
    exponent = 3 * floor(log10(abs(value)) / 3)
    if exponent not in prefixes:
        return f"{number(value, digits)} {unit}"
    return f"{number(value / 10**exponent, digits)} {prefixes[exponent]}{unit}"
