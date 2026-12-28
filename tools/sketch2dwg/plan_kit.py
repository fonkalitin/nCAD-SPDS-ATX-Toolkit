"""Параметрическая модель плана по эскизу: геометрия, симметрия, превью, DXF и сущности CAD-моста.

Координаты в миллиметрах. Дуги полилиний задаются центром окружности, bulge считается при
экспорте по порядку вершин, поэтому поворот и зеркалирование не требуют правки знаков.
"""
from __future__ import annotations

import copy
import math
from dataclasses import dataclass, field

Point = tuple[float, float]


@dataclass
class Entity:
    kind: str                      # circle | poly | line
    layer: str
    points: list[Point]            # circle: [center]; line: [a, b]; poly: вершины
    radius: float = 0.0
    arcs: dict[int, Point] = field(default_factory=dict)   # вершина -> центр дуги к следующей
    closed: bool = True


@dataclass
class Hatch:
    loops: list[int]               # первый контур внешний, остальные — отверстия
    pattern: str = "SOLID"
    scale: float = 1.0
    angle: float = 0.0
    layer: str = "Штриховка"


def bulge(p: Point, q: Point, center: Point) -> float:
    """Bulge малой дуги от p до q по окружности с центром center."""
    a0 = math.atan2(p[1] - center[1], p[0] - center[0])
    a1 = math.atan2(q[1] - center[1], q[0] - center[0])
    sweep = (a1 - a0 + math.pi) % (2 * math.pi) - math.pi
    return math.tan(sweep / 4)


def rotate(p: Point, angle: float, about: Point = (0.0, 0.0)) -> Point:
    c, s = math.cos(angle), math.sin(angle)
    x, y = p[0] - about[0], p[1] - about[1]
    return (about[0] + x * c - y * s, about[1] + x * s + y * c)


def mirror(p: Point, axis: str, at: float = 0.0) -> Point:
    """Отражение относительно прямой x=at (axis='x') или y=at (axis='y')."""
    return (2 * at - p[0], p[1]) if axis == "x" else (p[0], 2 * at - p[1])


def on_circle(center: Point, radius: float, *, x: float | None = None, y: float | None = None,
              sign: int = 1) -> Point:
    """Точка окружности с заданной координатой x или y (sign выбирает ветвь)."""
    if x is not None:
        return (x, center[1] + sign * math.sqrt(radius ** 2 - (x - center[0]) ** 2))
    return (center[0] + sign * math.sqrt(radius ** 2 - (y - center[1]) ** 2), y)


class Plan:
    def __init__(self):
        self.layers: dict[str, dict] = {}
        self.entities: list[Entity] = []
        self.hatches: list[Hatch] = []

    # --- слои и примитивы -------------------------------------------------
    def layer(self, name: str, color: int = 7, lineweight: int = 25, linetype: str | None = None):
        self.layers[name] = {"color_aci": color, "lineweight_hundredth_mm": lineweight, "linetype": linetype}

    def _add(self, e: Entity) -> int:
        self.entities.append(e)
        return len(self.entities) - 1

    def circle(self, center: Point, radius: float, layer: str = "Стены") -> int:
        return self._add(Entity("circle", layer, [center], radius=radius))

    def line(self, a: Point, b: Point, layer: str = "Стены") -> int:
        return self._add(Entity("line", layer, [a, b], closed=False))

    def poly(self, points: list[Point], arcs: dict[int, Point] | None = None, layer: str = "Стены",
             closed: bool = True) -> int:
        return self._add(Entity("poly", layer, list(points), arcs=dict(arcs or {}), closed=closed))

    def rect(self, corner: Point, width: float, height: float, layer: str = "Стены") -> int:
        x, y = corner
        return self.poly([(x, y), (x + width, y), (x + width, y + height), (x, y + height)], layer=layer)

    def hatch(self, outer: int, holes: list[int] = (), pattern: str = "SOLID", scale: float = 1.0,
              angle: float = 0.0, layer: str = "Штриховка") -> int:
        self.hatches.append(Hatch([outer, *holes], pattern, scale, angle, layer))
        return len(self.hatches) - 1

    # --- симметрия ----------------------------------------------------------
    def copy(self, ids: list[int], transform) -> list[int]:
        """Копии сущностей ids и штриховок, целиком опирающихся на них. Возвращает новые индексы."""
        mapping = {}
        for i in ids:
            e = copy.deepcopy(self.entities[i])
            e.points = [transform(p) for p in e.points]
            e.arcs = {k: transform(c) for k, c in e.arcs.items()}
            mapping[i] = self._add(e)
        for h in list(self.hatches):
            if all(i in mapping for i in h.loops):
                self.hatches.append(Hatch([mapping[i] for i in h.loops], h.pattern, h.scale, h.angle, h.layer))
        return [mapping[i] for i in ids]

    def mirrored(self, ids: list[int], axis: str, at: float = 0.0) -> list[int]:
        return self.copy(ids, lambda p: mirror(p, axis, at))

    def rotated(self, ids: list[int], angle: float, about: Point = (0.0, 0.0)) -> list[int]:
        return self.copy(ids, lambda p: rotate(p, angle, about))

    def polar(self, ids: list[int], count: int, about: Point = (0.0, 0.0)) -> list[int]:
        """Круговой массив: добавляет count-1 повёрнутых копий."""
        out = []
        for k in range(1, count):
            out += self.rotated(ids, 2 * math.pi * k / count, about)
        return out

    # --- геометрия для экспорта ----------------------------------------------
    def vertices(self, e: Entity) -> list[tuple[float, float, float]]:
        n = len(e.points)
        return [(round(p[0], 4), round(p[1], 4),
                 round(bulge(p, e.points[(i + 1) % n], e.arcs[i]), 9) if i in e.arcs else 0.0)
                for i, p in enumerate(e.points)]

    def outline(self, e: Entity, steps: int = 24) -> list[Point]:
        """Ломаная аппроксимация контура для превью."""
        if e.kind == "circle":
            (cx, cy), r = e.points[0], e.radius
            return [(cx + r * math.cos(2 * math.pi * k / 96), cy + r * math.sin(2 * math.pi * k / 96)) for k in range(97)]
        if e.kind == "line":
            return list(e.points)
        pts = []
        n = len(e.points)
        for i, p in enumerate(e.points):
            if i == n - 1 and not e.closed:
                pts.append(p)
                break
            pts.append(p)
            if i in e.arcs:
                q, c = e.points[(i + 1) % n], e.arcs[i]
                r = math.dist(p, c)
                a0 = math.atan2(p[1] - c[1], p[0] - c[0])
                sweep = 4 * math.atan(bulge(p, q, c))
                pts += [(c[0] + r * math.cos(a0 + sweep * k / steps), c[1] + r * math.sin(a0 + sweep * k / steps))
                        for k in range(1, steps)]
        if e.closed:
            pts.append(pts[0])
        return pts

    def bounds(self) -> tuple[float, float, float, float]:
        xs, ys = [], []
        for e in self.entities:
            for x, y in self.outline(e):
                xs.append(x)
                ys.append(y)
        return min(xs), min(ys), max(xs), max(ys)

    # --- DXF ------------------------------------------------------------------
    def to_dxf(self, path: str, axis_dash: float = 1200):
        import ezdxf
        from ezdxf import const

        doc = ezdxf.new("R2018", setup=False)
        doc.units = ezdxf.units.MM
        doc.header["$MEASUREMENT"] = 1
        doc.header["$INSUNITS"] = 4
        for name, p in self.layers.items():
            layer = doc.layers.add(name, color=p["color_aci"])
            layer.dxf.lineweight = p["lineweight_hundredth_mm"]
            if p.get("linetype"):
                lt = p["linetype"]
                if lt not in doc.linetypes:
                    g = axis_dash / 4
                    doc.linetypes.add(lt, pattern=[axis_dash + 2 * g, axis_dash, -g, 0, -g], description=lt)
                layer.dxf.linetype = lt
        msp = doc.modelspace()
        for e in self.entities:
            attrs = {"layer": e.layer}
            if e.kind == "circle":
                msp.add_circle(e.points[0], e.radius, dxfattribs=attrs)
            elif e.kind == "line":
                msp.add_line(e.points[0], e.points[1], dxfattribs=attrs)
            else:
                msp.add_lwpolyline(self.vertices(e), format="xyb", close=e.closed, dxfattribs=attrs)
        for h in self.hatches:
            hatch = msp.add_hatch(color=ezdxf.colors.BYLAYER, dxfattribs={"layer": h.layer})
            if h.pattern.upper() == "SOLID":
                hatch.set_solid_fill(color=ezdxf.colors.BYLAYER)
            else:
                hatch.set_pattern_fill(h.pattern, color=ezdxf.colors.BYLAYER, scale=h.scale, angle=h.angle)
            for k, i in enumerate(h.loops):
                e = self.entities[i]
                flags = const.BOUNDARY_PATH_EXTERNAL if k == 0 else const.BOUNDARY_PATH_OUTERMOST
                if e.kind == "circle":
                    hatch.paths.add_edge_path(flags=flags).add_arc(e.points[0], e.radius, 0, 360)
                else:
                    hatch.paths.add_polyline_path(self.vertices(e), is_closed=True, flags=flags)
        x0, y0, x1, y1 = self.bounds()
        doc.set_modelspace_vport(height=(y1 - y0) * 1.15, center=((x0 + x1) / 2, (y0 + y1) / 2))
        doc.saveas(path)

    # --- сущности для cad__nanocad.create_entities -------------------------------
    def bridge_entities(self) -> list[dict]:
        out = []
        for e in self.entities:
            if e.kind == "circle":
                out.append({"type": "Circle", "layer": e.layer, "center": list(e.points[0]), "radius": e.radius})
            elif e.kind == "line":
                out.append({"type": "Line", "layer": e.layer, "start": list(e.points[0]), "end": list(e.points[1])})
            else:
                verts = [{"point": [x, y], **({"bulge": b} if b else {})} for x, y, b in self.vertices(e)]
                out.append({"type": "Polyline", "layer": e.layer, "closed": e.closed, "vertices": verts})
        return out

    def bridge_hatches(self, handles: list[str]) -> list[dict]:
        out = []
        for h in self.hatches:
            item = {"type": "Hatch", "layer": h.layer, "pattern_name": h.pattern,
                    "boundary_groups": [[handles[i]] for i in h.loops]}
            if h.pattern.upper() != "SOLID":
                item["pattern_scale"] = h.scale
                if h.angle:
                    item["pattern_angle"] = math.radians(h.angle) % (2 * math.pi)
            out.append(item)
        return out

    # --- превью ---------------------------------------------------------------
    def preview(self, path: str, sketch: str | None = None, calib: dict | None = None, size: int = 1000):
        """PNG превью. С sketch и calib рисует контуры поверх эскиза для сверки.

        calib: grid.json из sketch_grid.py плюс "cell_mm" — пиксель начала координат, шаг клетки
        в пикселях (число или [x, y]) и размер клетки в мм (ось Y эскиза направлена вниз).
        """
        from PIL import Image, ImageDraw

        if sketch and calib:
            img = Image.open(sketch).convert("RGB")
            img = Image.blend(img, Image.new("RGB", img.size, "white"), 0.35)
            ox, oy = calib["origin_px"]
            pitch = calib["pitch_px"]
            kx, ky = (pitch, pitch) if isinstance(pitch, (int, float)) else pitch
            kx, ky = kx / calib.get("cell_mm", 1000), ky / calib.get("cell_mm", 1000)
            scale = max(1, round(size / max(img.size)))
            img = img.resize((img.width * scale, img.height * scale))
            px = lambda p: ((ox + p[0] * kx) * scale, (oy - p[1] * ky) * scale)  # noqa: E731
            fill = None
        else:
            x0, y0, x1, y1 = self.bounds()
            span = max(x1 - x0, y1 - y0) * 1.08
            k = size / span
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            img = Image.new("RGB", (size, size), "white")
            px = lambda p: (size / 2 + (p[0] - cx) * k, size / 2 - (p[1] - cy) * k)  # noqa: E731
            fill = True
        dr = ImageDraw.Draw(img, "RGBA")
        if fill:
            for h in self.hatches:
                shade = (120, 120, 120, 255) if h.pattern.upper() == "SOLID" else (200, 200, 200, 255)
                for n, i in enumerate(h.loops):
                    dr.polygon([px(q) for q in self.outline(self.entities[i])], fill=shade if n == 0 else (255, 255, 255, 255))
        color = (220, 0, 0, 230) if sketch else (0, 0, 0, 255)
        for e in self.entities:
            axis = bool(self.layers.get(e.layer, {}).get("linetype"))
            dr.line([px(q) for q in self.outline(e)], fill=(0, 120, 255, 200) if axis else color, width=1 if axis else 2)
        img.save(path)
