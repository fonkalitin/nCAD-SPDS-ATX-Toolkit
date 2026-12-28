"""3D-модель в nanoCAD через ActiveX: выдавливание контуров плана, цилиндры, купола, арочные проёмы.

    python solid_kit.py SPEC3D.py --out X.dwg [--quiet-seconds 30] [--close]

SPEC3D.py задаёт build(m: Solids) и по желанию LAYERS {имя: цвет ACI}, EXPECTED_SOLIDS, VIEW (направление
взгляда), finish(m, doc) — шаг после построения (материалы и текстуры: tools/nanocad-textures). Тела пишутся только в новый документ; прежний активный документ возвращается в конце.
CAD-мост строит 3D лишь из отдельных отрезков и дуг по одному телу за вызов, поэтому здесь ActiveX.
"""
from __future__ import annotations

import argparse
import importlib.util
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SUBTRACT, UNION = 2, 0
PROGID = "nanoCADx64.Application.26.0"


def arch_matrix(angle: float, ox: float, oy: float, oz: float) -> list[list[float]]:
    """Перенос профиля: локальная x — поперёк, y — вверх (мировая Z), z — вдоль направления angle."""
    c, s = math.cos(angle), math.sin(angle)
    return [[-s, 0, c, ox], [c, 0, s, oy], [0, 1, 0, oz], [0, 0, 0, 1]]


def centroid(verts) -> tuple[float, float]:
    return sum(v[0] for v in verts) / len(verts), sum(v[1] for v in verts) / len(verts)


def strut_matrix(p1, p2) -> list[list[float]]:
    """Перенос тела, построенного вдоль Z с центром в начале координат, на отрезок p1-p2."""
    d = [b - a for a, b in zip(p1, p2)]
    n = math.sqrt(sum(c * c for c in d))
    w = [c / n for c in d]
    ref = (0.0, 0.0, 1.0) if abs(w[2]) < 0.9 else (1.0, 0.0, 0.0)
    u = [ref[1] * w[2] - ref[2] * w[1], ref[2] * w[0] - ref[0] * w[2], ref[0] * w[1] - ref[1] * w[0]]
    un = math.sqrt(sum(c * c for c in u))
    u = [c / un for c in u]
    v = [w[1] * u[2] - w[2] * u[1], w[2] * u[0] - w[0] * u[2], w[0] * u[1] - w[1] * u[0]]
    mid = [(a + b) / 2 for a, b in zip(p1, p2)]
    return [[u[0], v[0], w[0], mid[0]], [u[1], v[1], w[1], mid[1]], [u[2], v[2], w[2], mid[2]], [0, 0, 0, 1]]


class Solids:
    def __init__(self, doc, layers: dict[str, int] | None = None):
        import pythoncom
        from win32com.client import VARIANT

        self._variant, self._pc = VARIANT, pythoncom
        self.doc, self.ms = doc, doc.ModelSpace
        for name, color in (layers or {}).items():
            self.doc.Layers.Add(name).Color = color
        self.layer = "0"

    def pt(self, x, y, z=0.0):
        return self._variant(self._pc.VT_ARRAY | self._pc.VT_R8, [float(x), float(y), float(z)])

    def _put(self, s):
        s.Layer = self.layer
        return s

    def move(self, s, dx=0.0, dy=0.0, dz=0.0):
        s.Move(self.pt(0, 0, 0), self.pt(dx, dy, dz))
        return s

    def prism(self, verts, z0: float, h: float):
        """Выдавливание замкнутого контура [(x, y, bulge)] (Plan.vertices) от z0 на высоту h."""
        flat = [c for x, y, _ in verts for c in (x, y)]
        p = self.ms.AddLightWeightPolyline(self._variant(self._pc.VT_ARRAY | self._pc.VT_R8, flat))
        p.Closed = True
        for i, (_, _, b) in enumerate(verts):
            if b:
                p.SetBulge(i, b)
        reg = self.ms.AddRegion(self._variant(self._pc.VT_ARRAY | self._pc.VT_DISPATCH, [p]))[0]
        s = self.ms.AddExtrudedSolid(reg, h, 0)
        reg.Delete()
        p.Delete()
        return self._put(self.move(s, dz=z0))

    def cylinder(self, cx, cy, z0, r, h):
        return self._put(self.ms.AddCylinder(self.pt(cx, cy, z0 + h / 2), r, h))

    def cone(self, cx, cy, z0, r, h):
        return self._put(self.ms.AddCone(self.pt(cx, cy, z0 + h / 2), r, h))

    def box(self, cx, cy, z0, lx, ly, h):
        return self._put(self.ms.AddBox(self.pt(cx, cy, z0 + h / 2), lx, ly, h))

    def ring(self, cx, cy, z0, r_out, r_in, h):
        s = self.cylinder(cx, cy, z0, r_out, h)
        s.Boolean(SUBTRACT, self.cylinder(cx, cy, z0 - 10, r_in, h + 20))
        return s

    def dome(self, cx, cy, z0, r, t):
        """Полусфера-оболочка толщиной t с центром основания (cx, cy, z0)."""
        s = self._put(self.ms.AddSphere(self.pt(cx, cy, z0), r))
        s.Boolean(SUBTRACT, self._put(self.ms.AddSphere(self.pt(cx, cy, z0), r - t)))
        s.Boolean(SUBTRACT, self.box(cx, cy, z0 - r - 10, 2 * r + 100, 2 * r + 100, r + 10))
        return s

    def arch(self, bx, by, angle, s0, s1, width, sill, spring):
        """Тело арочного проёма вдоль луча angle из (bx, by) на отрезке s0..s1; прямые стороны до spring."""
        w = width / 2
        s = self.prism([(-w, 0, 0), (w, 0, 0), (w, spring, 1.0), (-w, spring, 0)], 0, s1 - s0)
        m = arch_matrix(angle, bx + math.cos(angle) * s0, by + math.sin(angle) * s0, sill)
        s.TransformBy(self._variant(self._pc.VT_ARRAY | self._pc.VT_R8, m))
        return s

    def sphere(self, cx, cy, cz, r):
        return self._put(self.ms.AddSphere(self.pt(cx, cy, cz), r))

    def strut(self, p1, p2, r):
        """Цилиндр-стержень радиуса r между точками p1 и p2 (x, y, z)."""
        length = math.dist(p1, p2)
        s = self._put(self.ms.AddCylinder(self.pt(0, 0, 0), r, length))
        s.TransformBy(self._variant(self._pc.VT_ARRAY | self._pc.VT_R8, strut_matrix(p1, p2)))
        return s

    def torus(self, cx, cy, cz, r, tube, vertical_along: str | None = None):
        """Тор в плоскости XY; vertical_along="x" или "y" ставит его вертикально в плоскости XZ или YZ."""
        s = self._put(self.ms.AddTorus(self.pt(cx, cy, cz), r, tube))
        if vertical_along == "x":
            s.Rotate3D(self.pt(cx, cy, cz), self.pt(cx + 1, cy, cz), math.pi / 2)
        elif vertical_along == "y":
            s.Rotate3D(self.pt(cx, cy, cz), self.pt(cx, cy + 1, cz), math.pi / 2)
        return s

    def paint(self, s, aci: int):
        s.Color = aci
        return s

    def cut(self, target, *tools):
        for t in tools:
            target.Boolean(SUBTRACT, t)
        return target

    def join(self, target, *tools):
        for t in tools:
            target.Boolean(UNION, t)
        return target

    def count(self) -> int:
        return sum(1 for i in range(self.ms.Count) if self.ms.Item(i).ObjectName == "AcDb3dSolid")


def load_spec(path: Path):
    sys.path[:0] = [str(HERE), str(path.parent)]
    spec = importlib.util.spec_from_file_location("solid_spec", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run(spec_path: Path, out: Path, quiet_seconds: float = 0, close: bool = False) -> int:
    import win32com.client

    import deploy

    module = load_spec(spec_path)
    deploy.wait_quiet(quiet_seconds)
    app = win32com.client.GetActiveObject(PROGID)
    was = app.ActiveDocument
    doc = app.Documents.Add()
    try:
        m = Solids(doc, getattr(module, "LAYERS", None))
        module.build(m)
        solids = m.count()
        if hasattr(module, "finish"):
            module.finish(m, doc)
        vp = doc.ActiveViewport
        vp.Direction = m.pt(*getattr(module, "VIEW", (-1, -1.3, 0.8)))
        doc.ActiveViewport = vp
        app.ZoomExtents()
        out.parent.mkdir(parents=True, exist_ok=True)
        doc.SaveAs(str(out))
        print("сохранено:", out, "| тел:", solids)
        if close:
            doc.Close(False)
    finally:
        try:
            was.Activate()
        except Exception as e:
            print("не удалось вернуть прежний активный документ:", e)
    expected = getattr(module, "EXPECTED_SOLIDS", None)
    if expected is not None and solids != expected:
        raise SystemExit(f"тел {solids}, ожидалось {expected}")
    return solids


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("spec")
    ap.add_argument("--out", required=True, help="путь к итоговому DWG")
    ap.add_argument("--quiet-seconds", type=float, default=0, help="ждать паузы в журнале CAD-моста")
    ap.add_argument("--close", action="store_true", help="закрыть документ после сохранения")
    args = ap.parse_args()
    run(Path(args.spec).resolve(), Path(args.out).resolve(), args.quiet_seconds, args.close)


if __name__ == "__main__":
    main()
