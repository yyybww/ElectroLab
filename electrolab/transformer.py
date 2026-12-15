"""单相 50 Hz 变压器。各绕组参数均在本侧，余弦有效值相量，上端同名。"""
import cmath
from dataclasses import dataclass
import math

from .ac import ACPart, solve_ac
from .solver import CircuitError

FREQUENCY = 50
OMEGA = math.tau * FREQUENCY
MIN_PARAMETER, MAX_PARAMETER = 1e-9, 1e9


def check_number(name, x, *, zero=False, signed=False):
    if (type(x) not in (int, float) or abs(x) > MAX_PARAMETER or
            not math.isfinite(x) or (x < 0 and not signed) or
            (abs(x) < MIN_PARAMETER and not (zero and x == 0))):
        limits = "绝对值须在 10⁻⁹ 至 10⁹" if signed else "须在 10⁻⁹ 至 10⁹"
        raise CircuitError(f"{name} {limits} 之间{'或为零' if zero else ''}。")


@dataclass(frozen=True)
class Transformer:
    n1: int = 1000
    n2: int = 100
    voltage: float = 230
    rated_current: float = 1  # 二次额定电流
    ideal: bool = False
    r1: float = 45
    x1: float = 55
    r2: float = 0.45
    x2: float = 0.55
    rc: float = 46000
    xm: float = 12000

    def __post_init__(self):
        for n in (self.n1, self.n2):
            if type(n) is not int or not 1 <= n <= 10**6:
                raise CircuitError("匝数必须是 1 至 1000000 的整数。")
        if type(self.ideal) is not bool:
            raise CircuitError("模型选择无效。")
        check_number("一次额定电压", self.voltage)
        check_number("二次额定电流", self.rated_current)
        for key in ("r1", "r2", "rc", "xm", "x1", "x2"):
            check_number(key.upper(), getattr(self, key), zero=key in ("x1", "x2"))

    @property
    def a(self):
        return self.n1 / self.n2

    @property
    def z1(self):
        return 0j if self.ideal else complex(self.r1, self.x1)

    @property
    def z2(self):
        return 0j if self.ideal else complex(self.r2, self.x2)

    @property
    def ym(self):
        return 0j if self.ideal else 1 / self.rc - 1j / self.xm

    @property
    def transfer(self):
        """空载时 E₁ / U₁。"""
        return 1 / (1 + self.z1 * self.ym)

    @property
    def zout(self):
        """从二次端口看入的戴维南阻抗。"""
        return self.z2 + self.z1 * self.transfer / self.a**2

    @property
    def short_limit(self):
        """按单位电压的线性响应限流，绝不以额定电压运行短路。"""
        if self.ideal:
            raise CircuitError("理想变压器短路无有限解，请切换至实际模型。")
        i2 = self.transfer / self.a / self.zout
        i1 = i2 / self.a + i2 * self.z2 * self.a * self.ym
        return min(self.voltage * 0.1, self.rated_current / abs(i2),
                   self.rated_current / self.a / abs(i1))


@dataclass(frozen=True)
class Reading:
    u1: float
    e1: complex
    u2: complex
    i1: complex
    i2: complex
    im: complex
    load_primary: complex | None
    open_voltage: complex
    s1: complex
    s2: complex
    copper: float
    iron: float
    efficiency: float | None  # 比值
    regulation: float | None
    balance: float  # 复功率残差模，VA

    @property
    def voltage_ratio(self):
        return self.u1 / abs(self.u2) if self.u2 else None

    @property
    def current_ratio(self):
        return abs(self.i2) / abs(self.i1) if self.i1 else None


def _excitation(t, u, branch):
    """以 E₁ 为中间节点，合并二次串联阻抗，复用交流 MNA。"""
    if t.ideal:
        return complex(u)
    parts = [ACPart("U", "AC", "S", "0", u),
             ACPart("R1", "R", "S", "A" if t.x1 else "E", t.r1),
             ACPart("Rc", "R", "E", "0", t.rc),
             ACPart("Lm", "L", "E", "0", t.xm / OMEGA)]
    if t.x1:
        parts.append(ACPart("L1", "L", "A", "E", t.x1 / OMEGA))
    if branch is not None:
        x = branch.imag
        parts.append(ACPart("Rs", "R", "E", "B" if x else "0", branch.real))
        if x > 0:
            parts.append(ACPart("Ls", "L", "B", "0", x / OMEGA))
        elif x < 0:
            parts.append(ACPart("Cs", "C", "B", "0", -1 / (OMEGA * x)))
    return solve_ac(parts, FREQUENCY).voltages["E"]


def solve_transformer(t: Transformer, load: complex | None, *, voltage=None):
    """None 为空载，0 为受限短路，其余为二次负载 R+jX。I₁ 流入、I₂ 流出同名端。"""
    if load is not None:
        if type(load) not in (complex, int, float):
            raise CircuitError("二次负载必须是阻抗。")
        check_number("负载电阻", load.real, zero=True)
        check_number("负载电抗", load.imag, zero=True, signed=True)
    u = t.voltage if voltage is None else voltage
    check_number("一次试验电压", u)
    if load == 0 and u > t.short_limit:
        raise CircuitError("短路仅允许受限低压试验，请降低试验电压。")
    branch = None if load is None else t.a**2 * (t.z2 + load)
    e = _excitation(t, u, branch)
    i2 = 0j if branch is None else t.a * e / branch
    im = e * t.ym
    i1 = im + i2 / t.a
    u2 = e / t.a if load is None else i2 * load
    u20 = u * t.transfer / t.a
    s1 = u * i1.conjugate()
    s2 = 0j if load is None else abs(i2)**2 * load
    winding = abs(i1)**2 * t.z1 + abs(i2)**2 * t.z2
    core = abs(e)**2 * t.ym.conjugate()
    balance = abs(s1 - s2 - winding - core)
    scale = abs(s1) + abs(s2) + abs(winding) + abs(core)
    if (not all(map(cmath.isfinite, (e, i1, i2, u2, s1, s2, winding, core, balance)))
            or balance > 1e-9 * scale or abs(u - e - i1 * t.z1) > 1e-9 * u
            or abs(u20 - u2 - i2 * t.zout) > 1e-9 * abs(u20)
            or (load == 0 and max(abs(i1) * t.a, abs(i2)) > t.rated_current * (1 + 1e-9))):
        raise CircuitError("变压器解未通过电压、功率或限流校验，请检查参数量级。")
    pin = s2.real + winding.real + core.real
    if abs(s1.real - pin) > 1e-8 * pin:
        raise CircuitError("有功功率精度不足，请检查电抗与电阻的比例。")
    return Reading(u, e, u2, i1, i2, im, None if load is None else t.a**2 * load,
                   u20, s1, s2, winding.real, core.real, s2.real / pin if pin else None,
                   0.0 if t.ideal or load is None else
                   (abs(u20) - abs(u2)) / abs(u2) if u2 else None, balance)
