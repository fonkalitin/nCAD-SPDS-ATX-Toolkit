"""Калибровка эскиза на клетчатой бумаге: шаг сетки, разметка клеток, увеличенные фрагменты.

    python sketch_grid.py SKETCH.png --out DIR [--origin X Y] [--crop X0 Y0 X1 Y1 ...] [--zoom 3]

Пишет DIR/grid.json (pitch_px, phase_px, origin_px) и DIR/grid_overlay.png с номерами клеток
от начала координат (ось Y вверх). --origin задаёт пиксель центра симметрии/базовой точки,
он притягивается к ближайшему узлу сетки. Каждый --crop даёт DIR/crop_N.png с той же разметкой.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageOps


def _profile(dark: np.ndarray, axis: int) -> np.ndarray:
    """Средняя «тонкая темнота» вдоль оси: фон и крупные пятна вычитаются размытием."""
    line = dark.mean(axis=axis)
    k = 9
    smooth = np.convolve(line, np.ones(k) / k, mode="same")
    return np.clip(line - smooth, 0, None)


def detect_pitch(profile: np.ndarray, lo: int = 8, hi: int = 120) -> float:
    # Тонкие линии с дробным шагом ложатся через 23/24/23 px; без размытия пик на истинном
    # шаге слабее пиков на кратных ему.
    p = np.convolve(profile, [1, 4, 6, 4, 1], mode="same") / 16
    p = p - p.mean()
    hi = min(hi, len(p) // 3)
    corr = np.array([np.dot(p[:-lag], p[lag:]) / (len(p) - lag) for lag in range(lo, hi)])
    strong = corr.max() * 0.6
    # Первый сильный пик, а не кратный ему.
    for i in range(1, len(corr) - 1):
        if corr[i] >= strong and corr[i] >= corr[i - 1] and corr[i] >= corr[i + 1]:
            a, b, c = corr[i - 1], corr[i], corr[i + 1]
            shift = 0.5 * (a - c) / (a - 2 * b + c) if (a - 2 * b + c) else 0.0
            lag = lo + i + shift
            break
    else:
        lag = lo + int(corr.argmax())
    # Уточнение по дальним кратным: ошибка шага делится на число клеток.
    n = max(1, int(len(p) / lag) - 2)
    window = np.arange(max(lo, int(n * lag) - 4), min(len(p) - 1, int(n * lag) + 5))
    far = np.array([np.dot(p[:-w], p[w:]) / (len(p) - w) for w in window])
    return float(window[int(far.argmax())]) / n if n > 1 else float(lag)


def detect_phase(profile: np.ndarray, pitch: float) -> float:
    xs = np.arange(len(profile))
    best, phase = -1.0, 0.0
    for ph in np.arange(0, pitch, 0.25):
        idx = np.arange(ph, len(profile) - 1, pitch)
        score = np.interp(idx, xs, profile).sum()
        if score > best:
            best, phase = score, float(ph)
    return phase


def calibrate(path: str) -> dict:
    gray = np.asarray(ImageOps.grayscale(Image.open(path)), dtype=float)
    dark = 255 - gray
    px, py = _profile(dark, 0), _profile(dark, 1)
    pitch_x, pitch_y = detect_pitch(px), detect_pitch(py)
    return {"pitch_px": [round(pitch_x, 3), round(pitch_y, 3)],
            "phase_px": [round(detect_phase(px, pitch_x), 2), round(detect_phase(py, pitch_y), 2)]}


def snap_origin(calib: dict, origin: tuple[float, float]) -> list[float]:
    out = []
    for v, pitch, phase in zip(origin, calib["pitch_px"], calib["phase_px"]):
        out.append(round(phase + round((v - phase) / pitch) * pitch, 2))
    return out


def overlay(path: str, calib: dict, box=None, zoom: int = 2) -> Image.Image:
    img = ImageOps.autocontrast(ImageOps.grayscale(Image.open(path)), cutoff=2).convert("RGB")
    x0, y0, x1, y1 = box or (0, 0, img.width, img.height)
    img = img.crop((x0, y0, x1, y1)).resize(((x1 - x0) * zoom, (y1 - y0) * zoom))
    dr = ImageDraw.Draw(img, "RGBA")
    (pxx, pxy), (ox, oy) = calib["pitch_px"], calib.get("origin_px") or calib["phase_px"]
    i0, i1 = int(np.floor((x0 - ox) / pxx)), int(np.ceil((x1 - ox) / pxx))
    for i in range(i0, i1 + 1):
        x = (ox + i * pxx - x0) * zoom
        major = i % 5 == 0
        dr.line([(x, 0), (x, img.height)], fill=(255, 0, 0, 150 if major else 60), width=2 if i == 0 else 1)
        if major or zoom >= 3:
            dr.text((x + 2, 2), str(i), fill=(200, 0, 0, 255))
    j0, j1 = int(np.floor((y0 - oy) / pxy)), int(np.ceil((y1 - oy) / pxy))
    for j in range(j0, j1 + 1):
        y = (oy + j * pxy - y0) * zoom
        major = j % 5 == 0
        dr.line([(0, y), (img.width, y)], fill=(0, 0, 255, 150 if major else 60), width=2 if j == 0 else 1)
        if major or zoom >= 3:
            dr.text((2, y + 2), str(-j), fill=(0, 0, 200, 255))
    return img


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("sketch")
    ap.add_argument("--out", default=".")
    ap.add_argument("--origin", nargs=2, type=float, metavar=("X", "Y"))
    ap.add_argument("--crop", nargs=4, type=int, action="append", metavar=("X0", "Y0", "X1", "Y1"))
    ap.add_argument("--zoom", type=int, default=3)
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    calib = calibrate(args.sketch)
    if args.origin:
        calib["origin_px"] = snap_origin(calib, args.origin)
    calib["sketch"] = str(Path(args.sketch).resolve())
    (out / "grid.json").write_text(json.dumps(calib, ensure_ascii=False, indent=1), encoding="utf-8")
    overlay(args.sketch, calib, zoom=2 if max(Image.open(args.sketch).size) < 1200 else 1).save(out / "grid_overlay.png")
    for n, box in enumerate(args.crop or [], 1):
        overlay(args.sketch, calib, tuple(box), args.zoom).save(out / f"crop_{n}.png")
    print(json.dumps(calib, ensure_ascii=False))


if __name__ == "__main__":
    main()
