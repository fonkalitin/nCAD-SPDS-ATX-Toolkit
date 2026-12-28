import tempfile
import unittest
from pathlib import Path

import pymupdf

from bom_compare import compare_quantities
from drawing_space import classify_drawing_space, parse_scale_label, real_metres
from pdf_geom import displayed_segments, sum_paper_mm
from route_geom import centerline_from_pair, looks_like_outline, polyline_length
from scale import ScaleError, length_m, scale_ratio, scales_agree, tray_metres


class ScaleTests(unittest.TestCase):
    def test_dimension_gives_scale_and_metres(self):
        scale = scale_ratio(180.0, 6000.0)
        self.assertAlmostEqual(scale, 6000.0 / 180.0, places=3)
        self.assertAlmostEqual(length_m(180.0, scale), 6.0, places=3)

    def test_second_dimension_of_same_view_agrees(self):
        first = scale_ratio(180.0, 6000.0)
        second = scale_ratio(150.0, 5000.0)
        self.assertTrue(scales_agree(first, second))

    def test_uncalibrated_length_is_rejected(self):
        with self.assertRaises(ScaleError):
            length_m(100.0, None)

    def test_tray_pieces_are_three_metre_sections(self):
        self.assertEqual(tray_metres(4), 12.0)
        self.assertEqual(tray_metres(10), 30.0)

    def test_inset_scale_is_not_assumed_equal_to_main_view(self):
        inset = scale_ratio(120.0, 12000.0)
        other = scale_ratio(180.0, 6000.0)
        self.assertFalse(scales_agree(inset, other))


class BomTests(unittest.TestCase):
    def test_sheet_sum_matches_so(self):
        result = compare_quantities(
            [
                {"key": "лоток 100", "quantity": 10},
                {"key": "лоток 100", "quantity": 7},
            ],
            {"лоток 100": 17},
        )
        self.assertTrue(result["matched"])

    def test_short_washer_sum_is_a_mismatch(self):
        result = compare_quantities(
            [
                {"key": "шайба 10 узкая", "quantity": 3},
                {"key": "шайба 10 узкая", "quantity": 4},
            ],
            {"шайба 10 узкая": 9},
        )
        self.assertFalse(result["matched"])
        self.assertEqual(result["mismatches"][0]["sheets"], 7)


class PdfGeomTests(unittest.TestCase):
    def test_rotated_page_keeps_line_length(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "plan.pdf"
            doc = pymupdf.open()
            page = doc.new_page(width=400, height=300)
            page.draw_line((40, 50), (40 + 180.0 / (25.4 / 72.0), 50), color=(0, 0, 0), width=0.7)
            page.set_rotation(90)
            doc.save(path)
            doc.close()
            opened = pymupdf.open(path)
            segments = displayed_segments(opened[0])
            opened.close()
            paper = sum_paper_mm(segments, color=(0.0, 0.0, 0.0))
            self.assertAlmostEqual(paper, 180.0, delta=0.6)


class DrawingSpaceTests(unittest.TestCase):
    def test_scale_label(self):
        self.assertEqual(parse_scale_label("M1:100"), 100)
        self.assertEqual(parse_scale_label("План М1:50"), 50)

    def test_paper_sheet_axis_step(self):
        self.assertEqual(classify_drawing_space(60.0, 6000.0, 100), "paper_mm")
        self.assertAlmostEqual(real_metres(60.0, "paper_mm", 100), 6.0)

    def test_model_millimetres(self):
        self.assertEqual(classify_drawing_space(6000.0, 6000.0, 100), "model_mm")
        self.assertAlmostEqual(real_metres(5300.0, "model_mm", None), 5.3)

    def test_unknown_space_is_not_converted(self):
        self.assertEqual(classify_drawing_space(80.0, 6000.0, 100), "unknown")
        with self.assertRaises(ScaleError):
            real_metres(80.0, "unknown", 100)


class RouteGeomTests(unittest.TestCase):
    def test_polyline_length(self):
        length = polyline_length([[0, 0], [3000, 0], [3000, 4000]])
        self.assertAlmostEqual(length, 7000.0)

    def test_paired_edges_count_once(self):
        self.assertAlmostEqual(centerline_from_pair(52.3, 51.9), 52.1)

    def test_long_narrow_outline_is_not_a_route(self):
        self.assertTrue(looks_like_outline(106.2, 52.3, 0.8, closed=False))
        self.assertFalse(looks_like_outline(12.0, 8.0, 4.0, closed=False))


if __name__ == "__main__":
    unittest.main()
