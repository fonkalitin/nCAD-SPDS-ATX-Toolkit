"""3D по плану round_hall_sym4.py: донжон с куполом, контрфорсы, галереи, четыре ротонды.

Что на плане не задано, додумано: центральный круг — башня 14 м с бойницами и шпилем; дуговые блоки —
контрфорсы; переходы 1 м — крытые галереи с арочным проходом 600 мм насквозь в зал; кольцевые корпуса —
ротонды 6,5 м с 8 окнами, наружным порталом и куполом-полусферой; простенки — пилоны 4,8 м; подиум в 2 ступени.
Контуры берутся из спецификации плана, поэтому правка плана сразу меняет модель.
"""
import math

import round_hall_sym4 as sym4
from solid_kit import Solids, centroid

LAYERS = {
    "3D_Подиум": 8, "3D_Башня": 41, "3D_Контрфорсы": 33, "3D_Галереи": 40, "3D_Стены_залов": 41,
    "3D_Пилоны": 43, "3D_Купола": 131, "3D_Шпили": 52,
}
EXPECTED_SOLIDS = 56
VIEW = (-1, -1.3, 0.8)

DIST, R_OUT, R_IN, R_HALL = sym4.DIST, sym4.R_OUT, sym4.R_IN, sym4.R_HALL
HALLS = [(DIST * math.cos(a), DIST * math.sin(a)) for a in (0, math.pi / 2, math.pi, 3 * math.pi / 2)]
TOWER_H, WALL_H, PIER_H, GALLERY_H, BUTTRESS_H, CORNICE = 14000, 6500, 4800, 3800, 7000, 400


def classify(plan):
    """Полилинии плана: пилоны (у центров залов), переходы (на осях), контрфорсы (остальные)."""
    piers, passages, blocks = [], [], []
    for e in plan.entities:
        if e.kind != "poly":
            continue
        v = plan.vertices(e)
        cx, cy = centroid(v)
        if min(math.dist((cx, cy), h) for h in HALLS) < R_IN:
            piers.append(v)
        elif min(abs(cx), abs(cy)) < 1:
            passages.append((v, math.atan2(cy, cx)))
        else:
            blocks.append(v)
    return piers, passages, blocks


def build(m: Solids):
    piers, passages, blocks = classify(sym4.build())
    assert (len(piers), len(passages), len(blocks)) == (32, 4, 4), (len(piers), len(passages), len(blocks))

    m.layer = "3D_Подиум"
    podium = m.cylinder(0, 0, -450, R_HALL + 1200, 300)
    m.join(podium, m.cylinder(0, 0, -150, R_HALL + 900, 150))
    for hx, hy in HALLS:
        m.join(podium, m.cylinder(hx, hy, -450, R_OUT + 600, 300), m.cylinder(hx, hy, -150, R_OUT + 300, 150))
    span, mid = DIST - R_OUT - R_HALL + 400, (R_HALL + DIST - R_OUT) / 2
    for _, a in passages:
        c, s = math.cos(a), math.sin(a)
        lx, ly = (span, 2000) if abs(c) > 0.5 else (2000, span)
        m.join(podium, m.box(c * mid, s * mid, -450, lx, ly, 450))

    m.layer = "3D_Башня"
    tower = m.cylinder(0, 0, 0, R_HALL, TOWER_H)
    m.join(tower, m.cylinder(0, 0, TOWER_H, R_HALL + 250, CORNICE))
    for level in (4500, 8500, 11800):
        for k in range(8):
            if level == 4500 and k % 2 == 0:
                continue
            a = k * math.pi / 4 + (0 if level == 8500 else math.pi / 8)
            m.cut(tower, m.arch(0, 0, a, R_HALL - 700, R_HALL + 300, 420, level, 1100))
    for _, a in passages:
        m.cut(tower, m.arch(0, 0, a, R_HALL - 900, R_HALL + 50, 600, 0, 2000))
    tz = TOWER_H + CORNICE
    m.layer = "3D_Купола"
    m.dome(0, 0, tz, R_HALL, 300)
    m.layer = "3D_Шпили"
    m.join(m.cylinder(0, 0, tz + R_HALL - 200, 550, 1500), m.cone(0, 0, tz + R_HALL + 1300, 700, 2600))

    m.layer = "3D_Контрфорсы"
    for v in blocks:
        m.prism(v, 0, BUTTRESS_H)

    m.layer = "3D_Галереи"
    for v, a in passages:
        m.cut(m.prism(v, 0, GALLERY_H), m.arch(0, 0, a, R_HALL - 1000, DIST - 1500, 600, 0, 2000))

    for hx, hy in HALLS:
        inward = math.atan2(-hy, -hx)
        m.layer = "3D_Стены_залов"
        w = m.ring(hx, hy, 0, R_OUT, R_IN, WALL_H)
        m.join(w, m.ring(hx, hy, WALL_H, R_OUT + 250, R_IN, CORNICE))
        for k in range(8):
            m.cut(w, m.arch(hx, hy, inward + math.pi / 8 + k * math.pi / 4, R_IN - 300, R_OUT + 300, 1000, 2200, 1600))
        m.cut(w, m.arch(hx, hy, inward + math.pi, R_IN - 300, R_OUT + 300, 1400, 0, 2400),
              m.arch(hx, hy, inward, R_IN - 300, R_OUT + 300, 600, 0, 2000))

        m.layer = "3D_Пилоны"
        for v in piers:
            cx, cy = centroid(v)
            if math.dist((cx, cy), (hx, hy)) > R_IN:
                continue
            p = m.prism(v, 0, PIER_H)
            a = math.atan2(cy - hy, cx - hx)
            if abs(math.remainder(a - inward - math.pi, 2 * math.pi)) < 0.1:
                m.cut(p, m.arch(hx, hy, a, 1500, R_IN + 100, 1400, 0, 2400))
            elif abs(math.remainder(a - inward, 2 * math.pi)) < 0.1:
                m.cut(p, m.arch(hx, hy, a, 1500, R_IN + 100, 600, 0, 2000))

        dz = WALL_H + CORNICE
        m.layer = "3D_Купола"
        m.dome(hx, hy, dz, R_OUT, 400)
        m.layer = "3D_Шпили"
        m.join(m.cylinder(hx, hy, dz + R_OUT - 250, 800, 1200), m.cone(hx, hy, dz + R_OUT + 950, 1000, 1800))
