"""Original print for the studio masthead. Rebuild with python cover.py."""

import numpy as np
from PIL import Image, ImageDraw

rng = np.random.default_rng(21)
w, h = 3000, 620
x, y = np.meshgrid(np.arange(w) / w, np.arange(h) / h)


def noise(a, b):
    return np.array(
        Image.fromarray(rng.normal(0, 1, (b, a)).astype("f")).resize(
            (w, h), Image.Resampling.BICUBIC
        )
    )


def layer(rgb, a):
    global pic
    a = np.clip(a, 0, 1)[..., None]
    pic = pic * (1 - a) + np.array(rgb) * a


grain = noise(w, h)
pic = np.full((h, w, 3), [243, 241, 233], dtype=float)
dist = np.hypot((x - 0.741) * w, (y - 0.515) * h)
layer([255, 74, 32], dist < 244 + grain * 0.9)
mist = noise(13, 24) + noise(32, 80) * 0.45 + noise(112, 150) * 0.24
layer([245, 241, 230], (mist - 1.3) * 0.34 * (y > 0.23))
for i, (points, c) in enumerate(
    [
        (
            [
                (0, 1.7),
                (0.36, 0.96),
                (0.50, 0.49),
                (0.57, 0.59),
                (0.67, 0.33),
                (0.74, 0.62),
                (0.88, 0.25),
                (1, 0.58),
            ],
            148,
        ),
        (
            [
                (0, 1.7),
                (0.42, 0.92),
                (0.56, 0.64),
                (0.61, 0.72),
                (0.685, 0.45),
                (0.74, 0.7),
                (0.86, 0.46),
                (0.92, 0.32),
                (1, 0.08),
            ],
            86,
        ),
        (
            [
                (0, 1.9),
                (0.39, 1.05),
                (0.54, 0.82),
                (0.605, 0.56),
                (0.635, 0.65),
                (0.67, 0.54),
                (0.77, 0.89),
                (0.88, 0.55),
                (1, 0.28),
            ],
            35,
        ),
        (
            [
                (0, 2),
                (0.46, 1.15),
                (0.61, 0.86),
                (0.66, 0.71),
                (0.73, 0.87),
                (0.85, 0.64),
                (0.94, 0.24),
                (1, 0.06),
            ],
            14,
        ),
        (
            [
                (0, 2),
                (0.55, 1.11),
                (0.695, 0.92),
                (0.75, 0.97),
                (0.87, 0.73),
                (1, 0.39),
            ],
            9,
        ),
    ]
):
    base = np.interp(x[0], *zip(*points))
    for n in [25, 60, 125, 280, 610, 1300]:
        base += (
            np.interp(x[0], np.linspace(0, 1, n), rng.normal(size=n))
            * 0.042
            * (25 / n) ** 0.64
        )
    depth = y - base
    slope = np.gradient(base, 7) * 150
    idx = np.clip((x * w + depth * 350 + 30 * noise(18, 12)).astype(int), 0, w - 1)
    shade = (
        noise(130, 28)
        + 0.6 * noise(450, 62)
        + 0.7 * grain
        + np.clip(-slope[idx], -1, 1) * 1.1
    )
    val = (
        c
        + (shade > 1.5 + i * 0.27 + np.maximum(0, depth) * 5) * (175 - c * 0.35)
        + np.clip(shade, -1, 1) * c * 0.13
    )
    layer(np.stack((val, val + 1, val - 2), -1), (depth > grain * 0.002))
layer([243, 241, 233], np.clip((0.59 - x) * 5, 0, 1))
pic += grain[..., None] * 9
im = Image.fromarray(pic.clip(0, 255).astype("uint8"))
d = ImageDraw.Draw(im)
for a, b, r in [
    (1680, 185, 20),
    (1740, 130, 14),
    (1780, 190, 10),
    (1840, 155, 17),
    (1885, 118, 8),
    (1600, 210, 9),
]:
    d.polygon(
        [
            (a - r, b - r * 0.32),
            (a - r * 0.45, b - r * 0.4),
            (a, b),
            (a + r * 0.45, b - r * 0.49),
            (a + r, b - r * 0.65),
            (a + r * 0.36, b - r * 0.27),
            (a, b + r * 0.21),
            (a - r * 0.5, b - r * 0.24),
        ],
        fill="#191912",
    )
im.save("static/ridge.webp", quality=91)
