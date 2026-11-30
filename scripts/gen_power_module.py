#!/usr/bin/env python3
"""电源模块原理图生成器（USB Type-C 5V 输入）。

唯一事实源：本脚本。生成物写到 .tmp/power-module.kicad_sch，人工核对 ERC 与网表后再
覆盖 hardware/power-module.kicad_sch。改动电路请改本脚本并重跑，不要手改生成物。

用法：python3 scripts/gen_power_module.py
"""
import math, os, uuid, re
from pathlib import Path

SYMDIR = "/usr/share/kicad/symbols"
BASE = Path(__file__).resolve().parent.parent
SOURCE = BASE / "hardware/power-module.kicad_sch"
OUT = BASE / ".tmp/power-module.kicad_sch"

# ---------- S 表达式工具 ----------
def find_block(text, start):
    """从 start（指向 '('）截取到配对的 ')'"""
    depth = 0
    for i in range(start, len(text)):
        if text[i] == '(':
            depth += 1
        elif text[i] == ')':
            depth -= 1
            if depth == 0:
                return text[start:i + 1]
    raise ValueError("unbalanced")

def lib_symbol(libfile, name):
    text = open(os.path.join(SYMDIR, libfile), encoding="utf-8").read()
    key = '(symbol "%s"' % name
    i = text.find(key)
    if i < 0:
        raise KeyError(name)
    return find_block(text, i)

def pins_of(block):
    """返回 [(number, x, y, angle, name)]"""
    out = []
    for m in re.finditer(r'\(pin\s+\w+\s+\w+', block):
        blk = find_block(block, m.start())
        at = re.search(r'\(at\s+([-\d.]+)\s+([-\d.]+)\s+(\d+)\)', blk)
        num = re.search(r'\(number\s+"([^"]*)"', blk)
        nm = re.search(r'\(name\s+"([^"]*)"', blk)
        out.append((num.group(1), float(at.group(1)), float(at.group(2)),
                    int(at.group(3)), nm.group(1) if nm else ""))
    return out

def pin_at(x, y, angle, px, py):
    """符号局部坐标 -> 图纸坐标。以 netlist 实测结果校准：
    angle 90 时 D_Schottky 的 K 落在下方，故取 X=x+px·cos−py·sin, Y=y−py·cos−px·sin"""
    t = math.radians(angle)
    return (x + px * math.cos(t) - py * math.sin(t),
            y - py * math.cos(t) - px * math.sin(t))

# ---------- 符号表 ----------
SYMBOLS = {
    # 位号: (符号库, 符号名, 显示值, (x, y, 旋转角))，坐标一律是 1.27mm 的整数倍
    "J1":   ("Connector.kicad_sym", "USB_C_Receptacle_USB2.0_16P", "TYPE-C 16P", (45.72, 69.85, 0)),
    "R9":   ("Device.kicad_sym",    "R",   "5.1k", (76.20, 63.50, 0)),
    "R10":  ("Device.kicad_sym",    "R",   "5.1k", (68.58, 66.04, 0)),
    "F1":   ("Device.kicad_sym",    "Polyfuse", "0.9A", (124.46, 54.61, 90)),
    "C1":   ("Device.kicad_sym",    "C_Polarized_US", "100µF", (139.70, 66.04, 0)),
    "C2":   ("Device.kicad_sym",    "C",   "100nF", (152.40, 66.04, 0)),
    "D1":   ("Device.kicad_sym",    "D_Schottky", "1N5822", (165.10, 66.04, 270)),
    "R1":   ("Device.kicad_sym",    "R",   "1k",   (215.90, 66.04, 0)),
    "LED1": ("Device.kicad_sym",    "LED", "红光", (215.90, 76.20, 90)),
    "TP1":  ("Connector.kicad_sym", "TestPoint", "TP_5V", (251.46, 54.61, 0)),
}
# ref -> (libfile, symbol name, reference designator, position)
POWER = {
    "P5V_1":  ("power.kicad_sym", "+5V", "#PWR01", (177.80, 54.61, 0)),
    "P5V_2":  ("power.kicad_sym", "+5V", "#PWR02", (201.93, 54.61, 0)),
    "PGND_1": ("power.kicad_sym", "GND", "#PWR10", (38.10, 97.79, 0)),
    "PGND_2": ("power.kicad_sym", "GND", "#PWR11", (152.40, 83.82, 0)),
    "PGND_3": ("power.kicad_sym", "GND", "#PWR12", (215.90, 80.01, 0)),
    # PWR_FLAG 直接挂在电源轨上，不做悬空的独立声明块
    "FLG_P":  ("power.kicad_sym", "PWR_FLAG", "#FLG01", (233.68, 52.07, 0)),
    "FLG_N":  ("power.kicad_sym", "PWR_FLAG", "#FLG02", (158.75, 78.74, 180)),
}
# ---------- 封装表（全直插，唯一例外是 J1）----------
# J1 是唯一贴片例外：16 触点 USB-C 市面无在产直插款（C456010 直插 6 触点已停产、
# C393939 已停产）。选用 16 个贴片焊盘 + 4 个插件定位脚的母座（LCSC C668624 同类）。
FOOTPRINTS = {
    "J1":   "Connector_USB:USB_C_Receptacle_HCTL_HC-TYPE-C-16P-01A",
    "F1":   "Fuse:Fuse_BelFuse_0ZRE0075FF_L11.5mm_W4.8mm",
    "D1":   "Diode_THT:D_DO-201AD_P12.70mm_Horizontal",
    "C1":   "Capacitor_THT:CP_Radial_D5.0mm_P2.00mm",
    "C2":   "Capacitor_THT:C_Rect_L7.0mm_W2.5mm_P5.00mm",
    "R1":   "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal",
    "R9":   "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal",
    "R10":  "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal",
    "LED1": "LED_THT:LED_D3.0mm",
    "TP1":  "TestPoint:TestPoint_Keystone_5000-5004_Miniature",
}

# ---------- 校验引脚 ----------
print("== pin map ==")
P = {}
for ref, (libf, name, val, (x, y, a)) in SYMBOLS.items():
    blk = lib_symbol(libf, name)
    ps = pins_of(blk)
    P[ref] = {n: pin_at(x, y, a, px, py) for n, px, py, pa, pn in ps}
    print(ref, name, [(n, pn, tuple(round(v, 2) for v in P[ref][n])) for n, px, py, pa, pn in ps])
for ref, (libf, name, val, (x, y, a)) in POWER.items():
    blk = lib_symbol(libf, name)
    P[ref] = {n: pin_at(x, y, a, px, py) for n, px, py, pa, pn in pins_of(blk)}
    print(ref, name, list(P[ref]))

def p(ref, num):
    return P[ref][num]

# ---------- lib_symbols ----------
libparts = []
seen = set()
for ref, (libf, name, val, pos) in list(SYMBOLS.items()) + list(POWER.items()):
    lid = "%s:%s" % (libf.replace(".kicad_sym", "").replace("power", "power"),
                     name)
    if lid in seen:
        continue
    seen.add(lid)
    blk = lib_symbol(libf, name)
    blk = blk.replace('(symbol "%s"' % name, '(symbol "%s"' % lid, 1)
    libparts.append(blk)

# ---------- 生成 ----------
original = SOURCE.read_text(encoding="utf-8")
ROOT = re.search(r'\(uuid "([^"]+)"\)', original).group(1)
original_symbols = {}
for match in re.finditer(r'^\t\(symbol\n', original, re.MULTILINE):
    block = find_block(original, match.start() + 1)
    ref = re.search(r'\(property "Reference" "([^"]+)"', block).group(1)
    component_id = re.search(r'\(uuid "([^"]+)"\)', block).group(1)
    pin_ids = dict(re.findall(r'\(pin "([^"]+)" \(uuid "([^"]+)"\)\)', block))
    original_symbols[ref] = (component_id, pin_ids)
_UID_NS = uuid.UUID("6f9619ff-8b86-d011-b42d-00c04fc964ff")
_uid_seq = [0]
def uid():
    """确定性 uuid：按调用顺序派生，保证同一份脚本重复生成得到字节一致的原理图。"""
    _uid_seq[0] += 1
    return str(uuid.uuid5(_UID_NS, "power-module-v1-%d" % _uid_seq[0]))

def sym_instance(ref, libf, name, value, x, y, a, hide_value=False, is_power=False,
                 prop_pos=None, hide_ref=False):
    lid = "%s:%s" % (libf.replace(".kicad_sym", ""), name)
    blk = lib_symbol(libf, name)
    pins = pins_of(blk)
    # 位号与数值摆放
    if a in (0, 180):
        rx, ry = x + 2.54, y - 1.27
        vx, vy = x + 2.54, y + 1.905
    else:
        rx, ry = x - 1.27, y - 3.175
        vx, vy = x - 1.27, y + 2.54
    if prop_pos:
        rx, ry, vx, vy = prop_pos
    s = []
    s.append('\t(symbol')
    s.append('\t\t(lib_id "%s")' % lid)
    s.append('\t\t(at %s %s %d)' % (x, y, a))
    s.append('\t\t(unit 1)')
    s.append('\t\t(exclude_from_sim %s)' % ("yes" if is_power else "no"))
    s.append('\t\t(in_bom %s)' % ("no" if is_power else "yes"))
    s.append('\t\t(on_board %s)' % ("no" if is_power else "yes"))
    s.append('\t\t(dnp no)')
    component_id, pin_ids = original_symbols.get(ref, (None, {}))
    s.append('\t\t(uuid "%s")' % (component_id or uid()))
    # 属性文字角度是相对父符号的：符号转 90 度时属性写 90 才能横排。
    field_angle = a % 180
    s.append('\t\t(property "Reference" "%s"' % ref)
    s.append('\t\t\t(at %s %s %s)' % (rx, ry, field_angle))
    s.append('\t\t\t(effects (font (size 1.27 1.27)) (justify left)%s)' % (" (hide yes)" if hide_ref else ""))
    s.append('\t\t)')
    s.append('\t\t(property "Value" "%s"' % value)
    s.append('\t\t\t(at %s %s %s)' % (vx, vy, field_angle))
    s.append('\t\t\t(effects (font (size 1.27 1.27)) (justify left)%s)' % (" (hide yes)" if hide_value else ""))
    s.append('\t\t)')
    s.append('\t\t(property "Footprint" "%s"' % FOOTPRINTS.get(ref, ""))
    s.append('\t\t\t(at %s %s 0)' % (x, y))
    s.append('\t\t\t(effects (font (size 1.27 1.27)) (hide yes))')
    s.append('\t\t)')
    s.append('\t\t(property "Datasheet" "~"')
    s.append('\t\t\t(at %s %s 0)' % (x, y))
    s.append('\t\t\t(effects (font (size 1.27 1.27)) (hide yes))')
    s.append('\t\t)')
    s.append('\t\t(property "Description" ""')
    s.append('\t\t\t(at %s %s 0)' % (x, y))
    s.append('\t\t\t(effects (font (size 1.27 1.27)) (hide yes))')
    s.append('\t\t)')
    for n, px, py, pa, pn in pins:
        s.append('\t\t(pin "%s" (uuid "%s"))' % (n, pin_ids.get(n) or uid()))
    s.append('\t\t(instances')
    s.append('\t\t\t(project "power-module"')
    s.append('\t\t\t\t(path "/%s"' % ROOT)
    s.append('\t\t\t\t\t(reference "%s") (unit 1)' % ref)
    s.append('\t\t\t\t)')
    s.append('\t\t\t)')
    s.append('\t\t)')
    s.append('\t)')
    return "\n".join(s)

def wire(x1, y1, x2, y2):
    return ('\t(wire (pts (xy %s %s) (xy %s %s))\n'
            '\t\t(stroke (width 0) (type default))\n'
            '\t\t(uuid "%s")\n\t)' % (x1, y1, x2, y2, uid()))

def junction(x, y):
    return ('\t(junction (at %s %s) (diameter 0) (color 0 0 0 0)\n'
            '\t\t(uuid "%s")\n\t)' % (x, y, uid()))

def nc(x, y):
    return '\t(no_connect (at %s %s) (uuid "%s"))' % (x, y, uid())

def label(s, x, y, angle=0):
    return ('\t(label "%s"\n\t\t(at %s %s %d)\n'
            '\t\t(effects (font (size 1.27 1.27)) (justify left bottom))\n'
            '\t\t(uuid "%s")\n\t)' % (s, x, y, angle, uid()))

def text(s, x, y, size=1.27, bold=False, justify="left"):
    return ('\t(text "%s"\n\t\t(exclude_from_sim no)\n'
            '\t\t(at %s %s 0)\n'
            '\t\t(effects (font (size %s %s)%s) (justify %s bottom))\n'
            '\t\t(uuid "%s")\n\t)' % (s, x, y, size, size, " bold" if bold else "", justify, uid()))

def rect(x1, y1, x2, y2):
    """功能分区框，仿参考图的分格画法。"""
    return ('\t(rectangle (start %s %s) (end %s %s) '
            '(stroke (width 0.254) (type default)) (fill (type none)) (uuid "%s"))'
            % (x1, y1, x2, y2, uid()))

body = []

# ============ 画法：仿参考图「电源轨」风格 ============
# 每个功能块内部：一条上方电源轨 + 一条下方地轨，器件垂直挂在两轨之间，
# 串联器件（保险丝）横放在轨上，块与块之间只用网络标签 / 电源符号连接。
CELLS = [
    (15.0, 25.0, 105.0, 112.0, "Type-C 输入"),
    (105.0, 25.0, 195.0, 112.0, "保护与滤波"),
    (195.0, 25.0, 282.0, 112.0, "电源指示"),
]
for x1, y1, x2, y2, _ in CELLS:
    body.append(rect(x1, y1, x2, y2))
for x1, y1, x2, y2, nm in CELLS:
    body.append(text(nm, x2 - 4.0, y2 - 4.5, 2.5, justify="right"))

PROP_OVERRIDE = {
    "J1":   (30.48, 44.45, 30.48, 46.99),
    "R10":  (63.50, 64.77, 63.50, 67.31),
    "D1":   (168.91, 64.77, 168.91, 67.31),
    "LED1": (223.52, 74.30, 223.52, 76.84),
    "TP1":  (254.00, 53.34, 254.00, 55.88),
}

for ref, (libf, name, val, (x, y, a)) in SYMBOLS.items():
    body.append(sym_instance(ref, libf, name, val, x, y, a,
                             hide_value=(ref == "TP1"),
                             prop_pos=PROP_OVERRIDE.get(ref)))
for ref, (libf, name, val, (x, y, a)) in POWER.items():
    body.append(sym_instance(val, libf, name, name, x, y, a,
                             hide_value=(name == "PWR_FLAG"), hide_ref=True,
                             is_power=True, prop_pos=PROP_OVERRIDE.get(val)))

W = [
    # ---- Type-C 输入：VBUS 出线 + CC 下拉 + 底部地轨 ----
    (p("J1", "A4"), (85.09, 54.61)),      # VBUS -> 标签
    (p("J1", "A5"), (76.20, 59.69)),      # CC1 -> R9
    (p("J1", "B5"), (68.58, 62.23)),      # CC2 -> R10
    (p("R9", "2"),  (76.20, 92.71)),      # R9  -> 地轨
    (p("R10", "2"), (68.58, 92.71)),      # R10 -> 地轨
    ((38.10, 92.71), (45.72, 92.71)),     # 地轨左段
    ((45.72, 92.71), (76.20, 92.71)),     # 地轨右段
    ((38.10, 92.71), (38.10, 97.79)),     # 地轨 -> GND 符号
    # ---- 保护与滤波：VBUS 标签 -> F1 -> +5V 轨，C1/C2/D1 并联下地 ----
    ((110.49, 54.61), p("F1", "1")),      # VBUS 标签 -> F1
    (p("F1", "2"), (177.80, 54.61)),      # F1 -> +5V 轨
    ((139.70, 54.61), p("C1", "1")),      # +5V 轨 -> C1
    (p("C1", "2"), (139.70, 76.20)),
    ((152.40, 54.61), p("C2", "1")),
    (p("C2", "2"), (152.40, 76.20)),
    ((165.10, 54.61), p("D1", "1")),
    (p("D1", "2"), (165.10, 76.20)),
    ((139.70, 76.20), (165.10, 76.20)),   # 地轨
    ((152.40, 76.20), (152.40, 83.82)),   # 地轨 -> GND 符号
    ((158.75, 76.20), (158.75, 78.74)),   # 地轨 -> PWR_FLAG（GND 声明）
    # ---- 电源指示：+5V 轨上取电，R1 串 LED 下地 ----
    ((201.93, 54.61), (251.46, 54.61)),   # +5V 轨
    ((233.68, 54.61), (233.68, 52.07)),   # +5V 轨 -> PWR_FLAG（+5V 声明）
    ((215.90, 54.61), p("R1", "1")),
    (p("R1", "2"), p("LED1", "2")),
]
for (x1, y1), (x2, y2) in W:
    body.append(wire(round(x1, 2), round(y1, 2), round(x2, 2), round(y2, 2)))

# 引出点连接点
for jx, jy in [(38.10, 92.71), (45.72, 92.71), (68.58, 92.71),
               (139.70, 54.61), (152.40, 54.61), (165.10, 54.61),
               (152.40, 76.20), (215.90, 54.61), (233.68, 54.61),
               (158.75, 76.20)]:
    body.append(junction(jx, jy))

# 未连接引脚：D+ / D- / SBU1 / SBU2（纯供电用法）
for pin in ("A6", "A7", "A8", "B6", "B7", "B8"):
    x, y = p("J1", pin)
    body.append(nc(round(x, 2), round(y, 2)))

body.append(label("VBUS", 85.09, 54.61))
body.append(label("VBUS", 110.49, 54.61))

sch = '\n'.join([
    '(kicad_sch',
    '\t(version 20250114)',
    '\t(generator "eeschema")',
    '\t(generator_version "10.0")',
    '\t(uuid "%s")' % ROOT,
    '\t(paper "A4")',
    '\t(title_block',
    '\t\t(title "双通道数字电压表 - 电源模块")',
    '\t\t(date "2026-11-29")',
    '\t\t(rev "0.7")',
    '\t)',
    '\t(lib_symbols',
    '\n'.join(libparts),
    '\t)',
    '\n'.join(body),
    '\t(sheet_instances',
    '\t\t(path "/" (page "1"))',
    '\t)',
    '\t(embedded_fonts no)',
    ')',
    ''])

os.makedirs(os.path.dirname(OUT), exist_ok=True)
open(OUT, "w", encoding="utf-8").write(sch)
print("\nwrote", os.path.abspath(OUT), len(sch), "bytes")
