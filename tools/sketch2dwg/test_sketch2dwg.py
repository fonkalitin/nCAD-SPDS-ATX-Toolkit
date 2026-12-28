import math
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import deploy  # noqa: E402
import sketch_grid  # noqa: E402
from plan_kit import Plan, bulge, mirror, on_circle  # noqa: E402


class GeometryTest(unittest.TestCase):
    def test_bulge_of_quarter_arc(self):
        self.assertAlmostEqual(bulge((1, 0), (0, 1), (0, 0)), math.tan(math.pi / 8))
        self.assertAlmostEqual(bulge((0, 1), (1, 0), (0, 0)), -math.tan(math.pi / 8))

    def test_mirror_and_circle_point(self):
        self.assertEqual(mirror((3, 4), "y", 1), (3, -2))
        self.assertEqual(mirror((3, 4), "x"), (-3, 4))
        x, y = on_circle((0, 0), 5, y=3)
        self.assertAlmostEqual(x, 4)

    def test_mirror_keeps_arc_direction_valid(self):
        p = Plan()
        arc = p.poly([(1, 0), (0, 1), (0, 0)], arcs={0: (0, 0)})
        copy, = p.mirrored([arc], axis="y")
        e = p.entities[copy]
        self.assertEqual(e.points[:2], [(1, 0), (0, -1)])
        self.assertEqual(e.arcs, {0: (0, 0)})

    def test_polar_copies_hatches(self):
        p = Plan()
        c = p.circle((5, 0), 1)
        p.hatch(c)
        p.polar([c], 4)
        self.assertEqual(len(p.entities), 4)
        self.assertEqual(len(p.hatches), 4)


class SketchGridTest(unittest.TestCase):
    def test_calibrate_synthetic_grid(self):
        pitch, phase = 23.5, 7.0
        img = Image.new("L", (600, 400), 255)
        d = ImageDraw.Draw(img)
        for k in range(30):
            v = round(phase + k * pitch)
            d.line([(v, 0), (v, 399)], fill=180)
            d.line([(0, v), (599, v)], fill=180)
        d.ellipse([200, 100, 400, 300], outline=0, width=4)
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp) / "grid.png")
            img.save(path)
            calib = sketch_grid.calibrate(path)
        for got in calib["pitch_px"]:
            self.assertAlmostEqual(got, pitch, delta=0.1)
        for got in calib["phase_px"]:
            self.assertAlmostEqual(got, phase, delta=1.0)
        self.assertEqual(sketch_grid.snap_origin(calib, (300, 200))[0],
                         round(calib["phase_px"][0] + 12 * calib["pitch_px"][0], 2))


class ExampleTest(unittest.TestCase):
    def test_round_hall_counts_and_dxf(self):
        spec = deploy.load_spec(HERE / "examples" / "round_hall_plan.py")
        plan = spec.build()
        self.assertEqual(dict(deploy.expected_counts(plan)), {"Circle": 7, "Polyline": 24, "Line": 2, "Hatch": 27})
        import ezdxf
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp) / "plan.dxf")
            plan.to_dxf(path)
            kinds = [e.dxftype() for e in ezdxf.readfile(path).modelspace()]
        self.assertEqual(kinds.count("HATCH"), 27)
        self.assertEqual(kinds.count("LWPOLYLINE"), 24)


class SolidKitTest(unittest.TestCase):
    def test_arch_matrix_is_rotation_with_up_axis(self):
        import numpy as np

        import solid_kit
        m = np.array(solid_kit.arch_matrix(math.pi / 2, 10, 20, 30))
        self.assertAlmostEqual(np.linalg.det(m[:3, :3]), 1.0)
        np.testing.assert_allclose(m @ [0, 1, 0, 1], [10, 20, 31, 1], atol=1e-9)
        np.testing.assert_allclose(m @ [0, 0, 1, 1], [10, 21, 30, 1], atol=1e-9)

    def test_round_hall_3d_classifies_plan(self):
        sys.path.insert(0, str(HERE / "examples"))
        import round_hall_3d
        import round_hall_sym4
        piers, passages, blocks = round_hall_3d.classify(round_hall_sym4.build())
        self.assertEqual((len(piers), len(passages), len(blocks)), (32, 4, 4))
        self.assertEqual(sorted(round(math.degrees(a)) % 360 for _, a in passages), [0, 90, 180, 270])


if __name__ == "__main__":
    unittest.main()
