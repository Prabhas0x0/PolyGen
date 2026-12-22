"""Prompt to animated editorial art. A constrained local art director + deterministic renderer."""

import hashlib, random, math, json, re
import numpy as np
from PIL import Image, ImageDraw, ImageColor
from imageio_ffmpeg import write_frames
from providers.local import chat

themes = {
    "ember": ["#f8deab", "#ff4a16", "#ae4132", "#271519"],
    "ocean": ["#99daca", "#ffffc6", "#307e93", "#072337"],
    "midnight": ["#263258", "#fff9cd", "#616499", "#100d26"],
    "rose": ["#fbadbd", "#ffee99", "#d54864", "#370f30"],
    "forest": ["#d3dda6", "#ffe5a5", "#48856d", "#0a2624"],
    "mono": ["#e4e2d9", "#ffffff", "#828481", "#111212"],
}
scenes = ["mountains", "city", "ocean", "space", "dunes", "forest"]


def direct(prompt):
    def pick(options):
        return {"type": "string", "enum": list(options)}

    fields = dict(
        scene=pick(scenes),
        palette=pick(themes),
        weather=pick(["snow", "rain", "birds", "clear", "stars"]),
    )
    schema = dict(type="object", properties=fields, required=list(fields))
    try:
        answer, _ = chat(
            "gemma3:1b",
            "Choose the closest scene, weather and palette for this poster. Return JSON only. "
            + prompt,
            schema,
        )
        plan = json.loads(answer)
        assert all(plan[k] in v["enum"] for k, v in fields.items())
    except Exception:
        plan = dict(scene="mountains", palette="ember", weather="birds")
    for options, key in [
        (scenes, "scene"),
        (themes, "palette"),
        (fields["weather"]["enum"], "weather"),
    ]:
        for name in options:
            if re.search(r"\b" + name + r"\b", prompt.lower()):
                plan[key] = name
                break
    return plan


def render(prompt, out, video, *, story=False):
    import illustrator

    seed = int(hashlib.sha256(prompt.encode()).hexdigest()[:8], 16)
    items, place, words = illustrator.plan(prompt)
    if items:
        draw = illustrator.compose(items, place, words, seed)
        export(draw, out, video)
        return (
            " + ".join(item[0].replace("-", " ").title() for item in items)
            + " — "
            + prompt
        )
    if not place and not story:
        raise ValueError(
            "No supported subject found. Try a bird, a person, a rocket, an animal, a shape or a landscape."
        )
    if place:
        plan = dict(
            scene=place,
            palette=next(
                (k for k in themes if k in words and k != place),
                "midnight"
                if words & {"night", "stars"}
                else "ocean"
                if place == "ocean"
                else "forest"
                if place == "forest"
                else "ember",
            ),
            weather=next(
                (k for k in ("rain", "snow", "stars", "birds") if k in prompt.lower()),
                "clear",
            ),
        )
    else:
        plan = direct(prompt)
    scene = plan["scene"]
    rng = random.Random(seed)
    sky, sun, far, near = [
        np.array(ImageColor.getrgb(c)) for c in themes[plan["palette"]]
    ]

    def blend(a, b, t):
        return tuple((np.asarray(a) * (1 - t) + np.asarray(b) * t).astype(int))

    W, H = 1280, 720
    paper = np.random.default_rng(seed).normal(0, 5, (H, W, 1)).astype(np.int16)
    objects = [
        (rng.random() * W, rng.random() * H, rng.uniform(1, 4)) for _ in range(180)
    ]
    phases = [rng.random() * 9 for _ in range(8)]
    cx = rng.randint(435, 850)

    def draw(t):
        im = Image.new("RGB", (W, H))
        d = ImageDraw.Draw(im)
        for y in range(H):
            d.line((0, y, W, y), blend(sky, sun, 0.45 * y / H))
        if scene == "space" or plan["weather"] == "stars":
            for a, b, s in objects:
                d.ellipse(
                    (a, b, a + s, b + s),
                    blend(sky, sun, 0.63 + 0.35 * math.sin(a + 5 * t)),
                )
        cy = 295 - 97 * t
        radius = 158 + 12 * t
        d.ellipse((cx - radius, cy - radius, cx + radius, cy + radius), tuple(sun))
        if scene == "space":
            for a, b, s in objects[:9]:
                x = a - 120 * t * s
                d.ellipse((x, b, x + 14 * s, b + 14 * s), tuple(far))
            for j in range(6):
                r = 240 + 15 * j
                d.arc(
                    (cx - r, cy - r * 0.24, cx + r, cy + r * 0.24),
                    -12,
                    192,
                    fill=tuple(near),
                    width=3,
                )
        for i in range(6):
            c = blend(far, near, i / 5)
            base = 335 + 63 * i
            drift = (i + 1) * 38 * t
            points = []
            for x in range(-4, W + 6, 3):
                u = x + drift
                y = (
                    base
                    + 67 * math.sin(u * 0.006 + phases[i])
                    + 39 * math.sin(u * 0.014 + phases[5 - i])
                )
                if scene in ["mountains", "forest", "space"]:
                    y += sum(
                        26 / 2**k * math.sin(u * 0.032 * 2.23**k + phases[k + i % 3])
                        for k in range(5)
                    )
                if scene == "ocean":
                    y = (
                        base
                        + 17 * math.sin(0.01 * u + phases[i])
                        + 5 * math.cos(0.04 * u)
                    )
                if scene == "city":
                    y = base + 45
                points.append((x, y))
            d.polygon(points + [(W, H), (0, H)], fill=c)
            if scene == "forest":
                for x, y in points[::5]:
                    r = 13 + 14 * math.cos(x + drift)
                    d.polygon(
                        [(x - r, y + 12), (x, y - 4 * r), (x + r, y + 12)], fill=c
                    )
            if scene == "city":
                rr = random.Random(seed + i)
                for j in range(40):
                    x = j * 48 - drift
                    y = base - rr.randrange(0, 200)
                    d.rectangle((x, y, x + 49, base + 50), fill=c)
                    if j % 4 == 0:
                        d.line((x + 20, y, x + 20, y - 26), c, 3)
                    for h in range(y + 10, base, 17):
                        for k in range(4):
                            if rr.random() < 0.25:
                                d.rectangle(
                                    (x + 6 + k * 10, h, x + 10 + k * 10, h + 6),
                                    fill=tuple(sun),
                                )
            if scene == "ocean":
                for a, b, s in objects[:30]:
                    x = (a - drift) % W
                    d.line(
                        (x, base + 24 + b / 15, x + s * 14, base + 24 + b / 15),
                        blend(c, sun, 0.6),
                        2,
                    )
        if plan["weather"] == "birds":
            for a, b, s in objects[:9]:
                x = 140 + a * 0.48 + 230 * t
                y = 62 + b * 0.26 + 10 * math.sin(t * 9 + a)
                h = math.sin(21 * t + b) * s * 2
                d.line((x - s * 4, y - h, x, y, x + s * 4, y - h), tuple(near), 3)
        if plan["weather"] in ["rain", "snow"]:
            for a, b, s in objects:
                y = (b + 450 * t * s) % H
                x = (a - 100 * t) % W
                d.line(
                    (x, y, x + 3, y - (16 if plan["weather"] == "rain" else 2)),
                    (250, 250, 245),
                    int(s),
                )
        return (np.array(im) + paper).clip(0, 255).astype("uint8")

    export(draw, out, video)
    return " · ".join(v.capitalize() for v in plan.values()) + " — " + prompt


def export(draw, out, video):
    W, H = 1280, 720
    if video:
        writer = write_frames(
            str(out),
            (W, H),
            fps=24,
            codec="libx264",
            output_params=[
                "-preset",
                "veryfast",
                "-threads",
                "4",
                "-movflags",
                "+faststart",
            ],
        )
        writer.send(None)
        try:
            for i in range(120):
                writer.send(draw(i / 119).tobytes())
        finally:
            writer.close()
    else:
        frame = draw(0.5)
        (frame if isinstance(frame, Image.Image) else Image.fromarray(frame)).save(out)
