#!/usr/bin/env python3
"""
Procedural High-Resolution Overlays for Mode B (Dark Archival 2.5D Parallax).
Generates 100% original, watermark-free 1920x1080 RGBA assets under assets/overlays/:
  1. cracked_glass_edge.png   — subtle fractured archival glass rays ONLY along corners/edges
                                (central 72% stays crystal-clear for typography & faces!)
  2. fog_sheet_a.png          — drifting multi-octave FBM mist plate A (seamless X tileable)
  3. fog_sheet_b.png          — drifting multi-octave FBM mist plate B (warmer lower wisp)
  4. archival_scratches.png   — subtle vertical celluloid hairlines & emulsion specks
"""
from pathlib import Path
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFilter

W, H = 1920, 1080
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "overlays"
OUT.mkdir(parents=True, exist_ok=True)


def fbm_seamless_x(w, h, seed=42, octaves=5, base_gx=4, base_gy=3):
    rng = np.random.default_rng(seed)
    acc = np.zeros((h, w), dtype=np.float32)
    amp = 0.55
    norm = 0.0
    for o in range(octaves):
        gx = base_gx * (2 ** o)
        gy = max(2, base_gy * (2 ** o))
        grid = rng.random((gy, gx), dtype=np.float32)
        # Wrap horizontally for seamless GSAP horizontal drift
        grid_wrap = np.concatenate([grid, grid[:, :2]], axis=1)
        up = cv2.resize(grid_wrap, (w + int(2 * w / gx), h), interpolation=cv2.INTER_CUBIC)
        acc += up[:, :w] * amp
        norm += amp
        amp *= 0.52
    acc = (acc / max(norm, 1e-6))
    acc = (acc - acc.min()) / (acc.max() - acc.min() + 1e-6)
    return acc


def make_fog_sheets():
    # Sheet A: broad upper/mid drifting archival mist
    n1 = fbm_seamless_x(W, H, seed=1904, octaves=5, base_gx=3, base_gy=2)
    n1 = np.clip((n1 - 0.34) / 0.62, 0.0, 1.0) ** 1.35
    yy = np.linspace(0, 1, H, dtype=np.float32)[:, None]
    # Keep slightly stronger near bottom & sides, airy in upper middle
    v_mask = np.clip(0.35 + 0.65 * (yy ** 1.15), 0.0, 1.0)
    a1 = np.clip(n1 * v_mask * 215, 0, 255).astype(np.uint8)
    rgba1 = np.zeros((H, W, 4), dtype=np.uint8)
    rgba1[:, :, 0] = 198
    rgba1[:, :, 1] = 212
    rgba1[:, :, 2] = 216
    rgba1[:, :, 3] = a1
    Image.fromarray(rgba1, "RGBA").save(OUT / "fog_sheet_a.png", optimize=True)

    # Sheet B: lower wispy cool-parchment ground fog
    n2 = fbm_seamless_x(W, H, seed=1924, octaves=5, base_gx=4, base_gy=3)
    n2 = np.clip((n2 - 0.40) / 0.56, 0.0, 1.0) ** 1.5
    v_mask2 = np.clip(((yy - 0.25) / 0.75), 0.0, 1.0) ** 1.25
    a2 = np.clip(n2 * v_mask2 * 230, 0, 255).astype(np.uint8)
    rgba2 = np.zeros((H, W, 4), dtype=np.uint8)
    rgba2[:, :, 0] = 218
    rgba2[:, :, 1] = 214
    rgba2[:, :, 2] = 198
    rgba2[:, :, 3] = a2
    Image.fromarray(rgba2, "RGBA").save(OUT / "fog_sheet_b.png", optimize=True)
    print("[OK] fog_sheet_a.png & fog_sheet_b.png")


def trace_crack(draw_hi, draw_sh, rng, x0, y0, angle, length, width, depth=0):
    x, y = float(x0), float(y0)
    ang = float(angle)
    pts = [(x, y)]
    steps = max(4, int(length / 18))
    step_len = length / steps
    for i in range(steps):
        ang += float(rng.normal(0.0, 0.21))
        x += np.cos(ang) * step_len
        y += np.sin(ang) * step_len
        pts.append((x, y))
        # Stay gracefully outside the crisp center safe zone
        if 420 < x < W - 420 and 210 < y < H - 220 and depth > 0:
            break
        if depth < 2 and i > 1 and rng.random() < 0.26:
            fork = ang + rng.choice([-1, 1]) * float(rng.uniform(0.38, 0.92))
            trace_crack(draw_hi, draw_sh, rng, x, y, fork, length * rng.uniform(0.32, 0.56), max(1, width - 1), depth + 1)
    # Shadow offset for physical glass depth
    pts_sh = [(px + 2.0, py + 2.2) for px, py in pts]
    alpha_hi = max(85, 225 - depth * 52)
    alpha_sh = max(55, 165 - depth * 38)
    draw_sh.line(pts_sh, fill=(10, 22, 26, alpha_sh), width=max(1, int(width + 1)))
    draw_hi.line(pts, fill=(224, 240, 242, alpha_hi), width=max(1, int(width)))
    # Subtle prismatic cyan edge whisper on primary rays
    if depth == 0:
        pts_c = [(px - 1.5, py - 1.0) for px, py in pts]
        draw_hi.line(pts_c, fill=(150, 206, 212, 72), width=1)


def make_cracked_glass():
    rng = np.random.default_rng(1910)
    hi = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dh = ImageDraw.Draw(hi)
    ds = ImageDraw.Draw(sh)

    # Impact anchors firmly on outer bezel edges ONLY (leaves center 72% clean!)
    anchors = [
        (0, 140, 0.22, 340, 3.0),
        (0, 140, 0.68, 260, 2.4),
        (110, 0, 1.18, 270, 2.4),
        (W - 1, 210, 2.86, 360, 3.2),
        (W - 1, 210, 2.42, 250, 2.4),
        (W - 1, H - 180, -2.68, 390, 3.2),
        (W - 1, H - 180, -2.28, 280, 2.2),
        (180, H - 1, -1.02, 290, 2.8),
        (180, H - 1, -0.58, 260, 2.0),
        (W - 220, 0, 1.98, 230, 2.0),
    ]
    for x0, y0, ang, ln, w in anchors:
        trace_crack(dh, ds, rng, x0, y0, ang, ln, w, depth=0)

    # Subtle dusty rim vignette baked onto cracked glass sheet
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    dx = (xx - W * 0.5) / (W * 0.5)
    dy = (yy - H * 0.5) / (H * 0.5)
    r = np.sqrt(dx * dx + dy * dy)
    frost_noise = fbm_seamless_x(W, H, seed=1918, octaves=4, base_gx=6, base_gy=4)
    frost_a = np.clip((r - 0.72) / 0.55, 0.0, 1.0) ** 1.6 * (0.45 + 0.55 * frost_noise) * 110
    frost = np.zeros((H, W, 4), dtype=np.uint8)
    frost[:, :, 0] = 178
    frost[:, :, 1] = 202
    frost[:, :, 2] = 205
    frost[:, :, 3] = frost_a.astype(np.uint8)

    comp = Image.fromarray(frost, "RGBA")
    sh_blur = sh.filter(ImageFilter.GaussianBlur(radius=1.2))
    hi_glow = hi.filter(ImageFilter.GaussianBlur(radius=2.0))
    comp = Image.alpha_composite(comp, sh_blur)
    comp = Image.alpha_composite(comp, hi_glow)
    comp = Image.alpha_composite(comp, hi)
    comp.save(OUT / "cracked_glass_edge.png", optimize=True)
    print("[OK] cracked_glass_edge.png")


def make_archival_scratches():
    rng = np.random.default_rng(1926)
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # Sparse delicate vertical celluloid hairlines
    for _ in range(18):
        x = int(rng.integers(40, W - 40))
        y0 = int(rng.integers(0, H // 2))
        y1 = min(H, y0 + int(rng.integers(140, 760)))
        col = (232, 224, 204, int(rng.integers(24, 58))) if rng.random() < 0.6 else (10, 12, 14, int(rng.integers(28, 62)))
        d.line([(x, y0), (x + int(rng.integers(-2, 3)), y1)], fill=col, width=1)
    # Tiny emulsion specks
    for _ in range(160):
        x = int(rng.integers(0, W))
        y = int(rng.integers(0, H))
        rad = int(rng.integers(1, 3))
        if rng.random() < 0.55:
            d.ellipse([x - rad, y - rad, x + rad, y + rad], fill=(240, 232, 212, int(rng.integers(32, 95))))
        else:
            d.ellipse([x - rad, y - rad, x + rad, y + rad], fill=(12, 14, 16, int(rng.integers(32, 92))))
    img.save(OUT / "archival_scratches.png", optimize=True)
    print("[OK] archival_scratches.png")


if __name__ == "__main__":
    make_fog_sheets()
    make_cracked_glass()
    make_archival_scratches()
    print(f"DONE -> {OUT}")
