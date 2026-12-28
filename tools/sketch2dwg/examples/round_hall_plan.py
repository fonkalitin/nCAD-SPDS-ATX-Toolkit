"""План круглого здания по эскизу round_hall_sketch.png, достроенный до симметрии по обеим осям.

1 клетка = 1000 мм, начало координат — центр центрального зала. На эскизе нет верхнего зала:
он получен зеркалированием нижнего относительно оси X.
"""
import math

from plan_kit import Plan, on_circle

SKETCH = "round_hall_sketch.png"
CALIB = "round_hall_grid.json"
CELL_MM = 1000

R_HALL, R_BLOCK, BLOCK_OFFSET = 2400, 3100, 1000
PASS_W, DIST, R_OUT, R_IN = 1000, 9000, 5000, 4000
PIER_R0, PIER_W = 2000, 1200


def build() -> Plan:
    p = Plan()
    p.layer("Стены", 7, 50)
    p.layer("Штриховка", 8, 13)
    p.layer("Заливка", 253, 13)
    p.layer("Оси", 1, 18, linetype="ОСЕВАЯ")

    p.hatch(p.circle((0, 0), R_HALL), pattern="SOLID", layer="Заливка")

    h = PASS_W / 2
    xi = on_circle((0, 0), R_HALL, y=h)[0]
    xo = on_circle((DIST, 0), R_OUT, y=h, sign=-1)[0]
    passage = p.poly([(xi, -h), (xo, -h), (xo, h), (xi, h)], arcs={1: (DIST, 0), 3: (0, 0)})
    p.hatch(passage, pattern="ANSI37", scale=30)

    yi = on_circle((0, 0), R_HALL, x=BLOCK_OFFSET)[1]
    yo = on_circle((0, 0), R_BLOCK, x=BLOCK_OFFSET)[1]
    block = p.poly([(BLOCK_OFFSET, yi), (BLOCK_OFFSET, yo), (yo, BLOCK_OFFSET), (yi, BLOCK_OFFSET)],
                   arcs={1: (0, 0), 3: (0, 0)})
    p.hatch(block, pattern="ANSI37", scale=30)
    p.polar([passage, block], 4)

    for c in ((-DIST, 0), (DIST, 0)):
        p.circle(c, R_OUT)

    c = (0, -DIST)
    outer, inner = p.circle(c, R_OUT), p.circle(c, R_IN)
    p.hatch(outer, [inner], pattern="ANSI31", scale=40)
    x1 = on_circle((0, 0), R_IN, y=PIER_W / 2)[0]
    pier = p.poly([(c[0] + PIER_R0, c[1] - PIER_W / 2), (c[0] + x1, c[1] - PIER_W / 2),
                   (c[0] + x1, c[1] + PIER_W / 2), (c[0] + PIER_R0, c[1] + PIER_W / 2)], arcs={1: c})
    p.hatch(pier, pattern="ANSI37", scale=30)
    piers = [pier, *p.polar([pier], 8, about=c)]

    p.mirrored([outer, inner, *piers], axis="y")

    ext = DIST + R_OUT + 1000
    p.line((-ext, 0), (ext, 0), layer="Оси")
    p.line((0, -ext), (0, ext), layer="Оси")
    return p
