"""Local vector illustration. Only packaged artwork and numeric transforms enter SVG."""

import gzip, json, math, random, re
from pathlib import Path
from io import BytesIO
from collections import Counter

from PIL import Image
import resvg_py

ART = json.loads(
    gzip.decompress((Path(__file__).parent / "artwork/objects.json.gz").read_bytes())
)
COLORS = dict(
    red="#ed403a",
    orange="#ff7435",
    yellow="#ffc732",
    green="#00a36f",
    blue="#206ae7",
    purple="#884edd",
    pink="#f076a5",
    white="#fffef7",
    black="#192033",
    brown="#995737",
    teal="#009e9a",
    gold="#ffb922",
    cyan="#26cfd5",
    gray="#8996a2",
    grey="#8996a2",
    violet="#8642f5",
    navy="#182654",
)
SHAPES = set(
    "square triangle circle rectangle diamond star hexagon pentagon octagon oval sphere ball cube".split()
)
PEOPLE = set("girl boy man woman person".split())
LAND = {
    "mountain": "mountains",
    "peak": "mountains",
    "hills": "mountains",
    "hill": "mountains",
    "alpine": "mountains",
    "city": "city",
    "skyline": "city",
    "ocean": "ocean",
    "sea": "ocean",
    "coast": "ocean",
    "beach": "ocean",
    "space": "space",
    "galaxy": "space",
    "cosmos": "space",
    "desert": "dunes",
    "dune": "dunes",
    "forest": "forest",
    "woods": "forest",
}
SKIP = set(
    "sun cloud clouds rain snow night road sunset sunrise moon stars sky rainbow light cityscape mountain desert beach wind water wave waves milky-way cityscape-at-dusk shooting-star new full stop play up down right left back top end on cool free new ok art frame picture video film movie camera".split()
)
NAMES = {
    k: k
    for k in ART
    if k not in SKIP and len(k) > 2 and not re.search(r"-(light|dark|medium)$", k)
}
NAMES.update({k: k for k in SHAPES | PEOPLE | {"bird"}})
NAMES.update(
    {
        "kid": "boy",
        "child": "boy",
        "guy": "man",
        "lady": "woman",
        "human": "person",
        "men": "man",
        "women": "woman",
        "children": "boy",
        "baby-boy": "boy",
        "baby-girl": "girl",
        "teenager": "boy",
        "dude": "man",
        "people": "person",
        "car": "automobile",
        "race-car": "racing-car",
        "sports-car": "racing-car",
        "truck": "delivery-truck",
        "jeep": "sport-utility-vehicle",
        "plane": "airplane",
        "aeroplane": "airplane",
        "jet": "airplane",
        "bike": "bicycle",
        "motorbike": "motorcycle",
        "boat": "sailboat",
        "yacht": "sailboat",
        "ship": "ship",
        "ufo": "flying-saucer",
        "spaceship": "rocket",
        "spaceship-rocket": "rocket",
        "football": "soccer-ball",
        "soccer": "soccer-ball",
        "football-ball": "soccer-ball",
        "earth": "globe-showing-asia-australia",
        "world": "globe-showing-asia-australia",
        "planet": "ringed-planet",
        "saturn": "ringed-planet",
        "moon": "crescent-moon",
        "flower": "hibiscus",
        "tree": "deciduous-tree",
        "pine-tree": "evergreen-tree",
        "dinosaur": "t-rex",
        "kitty": "cat",
        "kitten": "cat",
        "puppy": "dog",
        "doggy": "dog",
        "bunny": "rabbit",
        "heart": "red-heart",
        "apple": "red-apple",
        "coffee": "hot-beverage",
        "pc": "desktop-computer",
        "phone": "mobile-phone",
        "computer": "laptop",
        "sparrow": "bird",
        "pigeon": "bird",
        "seagull": "bird",
        "fish": "fish",
        "rainbow": "rainbow",
        "sun": "sun",
        "cloud": "cloud",
        "sunset": "sunset",
        "sunrise": "sunrise",
    }
)
NAMES = {k: v for k, v in NAMES.items() if v in ART or v in SHAPES | PEOPLE}
VEHICLES = set(
    "automobile racing-car pickup-truck delivery-truck motorcycle bicycle sport-utility-vehicle police-car ambulance taxi bus train locomotive".split()
)
FLY = set(
    "bird butterfly airplane helicopter balloon rocket flying-saucer eagle dove parrot owl bat bee honeybee mosquito kite dragon".split()
)
SEA = set(
    "fish dolphin whale spouting-whale shark jellyfish octopus turtle mermaid tropical-fish".split()
)
SOFT = set("sun moon sunset sunrise star cloud tree rainbow".split())


def plan(prompt):
    words = re.findall("[a-z0-9]+", prompt.lower())
    words = [
        w
        if w in NAMES or w in LAND
        else w[:-3] + "y"
        if w.endswith("ies")
        else w[:-1]
        if w.endswith("s") and (w[:-1] in NAMES or w[:-1] in LAND)
        else w
        for w in words
    ]
    place = next((LAND[w] for w in words if w in LAND), None)
    found = []
    background = next(
        (a for a, b in zip(words, words[1:]) if b == "background" and a in COLORS), None
    )
    i = 0
    color = None
    while i < len(words):
        w = words[i]
        if w in COLORS:
            color = COLORS[w]
        if w in COLORS or (w == "rose" and "palette" in words):
            i += 1
            continue
        if w not in LAND:
            for size in range(min(5, len(words) - i), 0, -1):
                key = "-".join(words[i : i + size])
                if key in NAMES:
                    name = NAMES[key]
                    if (
                        name == "bird"
                        and place
                        and re.search(r"\bbirds\b", prompt.lower())
                        and not any(not f[2] for f in found)
                    ):
                        break
                    if not any(f[0] == name for f in found):
                        found.append((name, color, key in SOFT))
                        color = None
                    i += size - 1
                    break
        i += 1
    main = [(name, col) for name, col, soft in found if not soft]
    if not main and not place and found:
        main = [found[0][:2]]
    # Keep the background colour separate from the subject.
    return main[:3], place, set(words) | ({"bg-" + background} if background else set())


def shape(name, c):
    if name in ("circle", "oval", "sphere", "ball"):
        s = f'<ellipse rx="154" ry="{108 if name == "oval" else 154}" fill="{c}"/>'
        if name in ("sphere", "ball"):
            s += '<path d="M-138 68 Q65 120 110 -108 A154 154 0 0 1 -138 68" fill-opacity=".15"/><ellipse cx="-58" cy="-68" rx="40" ry="23" transform="rotate(-30 -58 -68)" fill="white" fill-opacity=".5"/>'
        return s
    if name in ("square", "rectangle"):
        return f'<rect x="-145" y="-145" width="290" height="{180 if name == "rectangle" else 290}" transform="translate(0 {55 if name == "rectangle" else 0})" fill="{c}"/>'
    if name == "cube":
        return f'<path d="M0 -170 150 -85 150 85 0 170 -150 85 -150 -85Z" fill="{c}"/><path d="M0 0 150 -85 150 85 0 170Z" fill-opacity=".2"/><path d="M0 0 150 -85 0 -170 -150 -85Z" fill="white" fill-opacity=".3"/>'
    n = dict(triangle=3, diamond=4, star=10, pentagon=5, hexagon=6, octagon=8)[name]
    points = []
    for i in range(n):
        a = math.tau * i / n
        r = 74 if n == 10 and i % 2 else 171
        points.append(f"{r * math.sin(a)},{-r * math.cos(a)}")
    return f'<polygon points="{" ".join(points)}" fill="{c}"/>'


def bird(c, t):
    wing = math.sin(t * math.tau * 8)
    return f'''<path d="M-10 5 Q-55 -60 -64 {-100 + 90 * wing} Q36 -90 50 0" fill="#203755"/>
    <path d="M-70 14 -204 -41 -175 -5 -211 2 -96 58Z" fill="#253955"/>
    <path d="M118 -56 188 -30 112 -14Z" fill="#ffa328"/>
    <path d="M-151 0 Q-39 0 30 -72 C94 -145 181 -41 113 45 Q-8 174 -151 0Z" fill="{c}"/>
    <path d="M-92 56 Q20 95 70 -10 Q86 -39 135 -25 Q116 116 -39 84Z" fill="#fff5d8"/>
    <circle cx="87" cy="-60" r="15" fill="white"/><circle cx="91" cy="-60" r="9" fill="#122441"/>
    <path d="M38 11 Q-5 -48 -106 -118 L-95 -73 -136 -88 -113 -42 -154 -48 Q-108 84 38 11" transform="rotate({-44 * wing} 26 11)" fill="#203755"/>'''


def human(name, c, t, words):
    walk = bool(words & {"run", "running", "walk", "walking", "dancing", "dance"})
    step = (
        math.sin(math.tau * (7 if words & {"run", "running"} else 4) * t) if walk else 0
    )
    sway = math.sin(math.tau * t * 2)
    ink = "#202238"
    skin = "#cb7952"
    s = ""
    for side in [-1, 1]:
        x = side * 44 + side * step * 53
        y = 208 - max(0, side * step) * 38
        s += f'<path d="M{side * 29} 35 L{x} {y}" stroke="{ink}" stroke-width="45"/><path d="M{x - 14} {y} h32 l12 19 h-58Z" fill="#fff8e5"/>'
    s += f'<g transform="translate({sway * 3} {sway * 3 - abs(step) * 8})">'
    if name in ("girl", "woman"):
        s += f'<rect x="-83" y="-239" rx="72" width="166" height="184" fill="{ink}"/>'
    for side in [-1, 1]:
        wave = side == 1 and words & {"wave", "waving", "waves", "hello"}
        x = side * (94 + step * 34 + sway * 3)
        end = f"{149 + 24 * sway} -157" if wave else f"{x} {37 - abs(step) * 35}"
        s += f'<path d="M{side * 46} -76 L{side * 87} -31 L{end}" stroke="{skin}" stroke-width="32" stroke-linecap="round"/>'
    s += f'''<path d="M-72 57 -68 -23 -92 -13 -108 -51 Q-83 -116 0 -113 Q83 -116 108 -51 L92 -13 68 -23 72 57Z" fill="{c}"/>
    <path d="M-24 -83 Q0 -53 24 -83" fill="none" stroke="white" stroke-width="5"/>
    <rect x="-23" y="-141" width="46" height="58" rx="20" fill="{skin}"/>
    <rect x="-68" y="-232" width="136" height="126" rx="60" fill="#eda16a"/>
    <path d="M-67 -148 Q-106 -248 -25 -241 Q28 -271 80 -229 L66 -157 Q48 -174 46 -207 Q-2 -180 -47 -194Z" fill="{ink}"/>
    <path d="M-15 -137 Q0 -125 16 -137" stroke="{ink}" stroke-width="4" fill="none" stroke-linecap="round"/>'''
    for x in [-27, 27]:
        s += f'<ellipse cx="{x}" cy="-163" rx="5" ry="{1 if 0.45 < t % 0.5 < 0.48 else 8}" fill="{ink}"/>'
    return s + "</g>"


def subject(name, color, t, words):
    if name in SHAPES:
        return shape(name, color or "#fd5626")
    if name in PEOPLE:
        return human(name, color or "#ff5c32", t, words)
    if name == "bird":
        return bird(color or "#3183ce", t)
    body = ART[name]
    if color:
        colors = Counter(
            x
            for x in re.findall(r'fill="(#[\da-fA-F]{6})"', body)
            if max(bytes.fromhex(x[1:])) - min(bytes.fromhex(x[1:])) > 45
        )
        if colors:
            body = body.replace(colors.most_common(1)[0][0], color)
    return '<g transform="scale(13) translate(-16 -16)">' + body + "</g>"


def compose(items, place, words, seed):
    primary = items[0][0]
    rng = random.Random(seed)
    pattern = primary in SHAPES and not place
    space = place == "space" or primary in {
        "rocket",
        "astronaut",
        "ringed-planet",
        "flying-saucer",
        "globe-showing-asia-australia",
    }
    night = space or words & {"night", "midnight", "dark", "starry"}
    road = (
        primary in VEHICLES or words & {"street", "road", "highway"} or place == "city"
    )
    sea = (
        primary in SEA
        or place == "ocean"
        or primary in {"sailboat", "ship", "speedboat"}
    )
    flight = primary in FLY or words & {"fly", "flying", "flies", "soaring", "soar"}
    sunset = words & {"sunset", "sunrise", "dusk", "ember"}
    sky = (
        "#141e40"
        if night
        else "#ffa078"
        if sunset
        else "#f5f0df"
        if pattern
        else rng.choice(["#a6dbed", "#9eddd9", "#a7d7f9", "#c5d6ff"])
    )
    for i, c in COLORS.items():
        if "bg-" + i in words:
            sky = c
    layers = [f'<rect width="1280" height="720" fill="{sky}"/>']
    if night:
        layers.extend(
            f'<circle cx="{rng.randrange(1280)}" cy="{rng.randrange(720)}" r="{rng.uniform(0.5, 2.8)}" fill="#fffbce"/>'
            for _ in range(170)
        )
    if pattern:
        layers.extend(
            f'<path d="M{i} 0v720 M0 {i}h1280" stroke="#6585a0" stroke-opacity=".15"/>'
            for i in range(0, 1280, 40)
        )
    elif not space and primary not in SEA:
        layers.append(
            f'<circle cx="{rng.choice([233, 1015])}" cy="170" r="89" fill="{"#fff4c8" if night else "#ffe789"}"/>'
        )
    clouds = [
        (rng.randrange(1500), rng.randrange(48, 332), rng.uniform(0.5, 1.4))
        for _ in range(7)
    ]
    terrain = []
    if not (pattern or space):
        if sea:
            terrain.append(
                f'<rect y="{0 if primary in SEA else 466}" width="1280" height="720" fill="{"#123a61" if night else "#188eb0"}"/>'
            )
        elif road:
            for x in range(0, 1280, 82):
                h = rng.randrange(100, 380)
                terrain.append(
                    f'<rect x="{x}" y="{520 - h}" width="81" height="{h}" fill="{rng.choice(["#304567", "#233858", "#405277"] if night else ["#779caa", "#7791af", "#5e8297"])}"/>'
                )
                terrain.extend(
                    f'<path d="M{x + 14} {y} h53" stroke="#ffe5a5" stroke-width="11" stroke-dasharray="12 8" stroke-opacity=".64"/>'
                    for y in range(544 - h, 505, 30)
                )
            terrain.append(
                '<path d="M0 491H1280V720H0Z" fill="#34364a"/><path d="M0 501H1280" stroke="#fbab63" stroke-width="8"/>'
            )
        else:
            far, near = (
                ("#364577", "#192b4d")
                if night
                else ("#ee9962", "#bc593a")
                if sunset or place == "dunes"
                else ("#51999b", "#20655e")
            )
            terrain.append(
                f'<path d="M0 513 Q300 280 650 523 T1280 422 V720H0Z" fill="{far}"/>'
            )
            if place == "mountains":
                terrain.append(
                    f'<path d="M0 555 291 201 655 558 950 176 1280 534V720H0Z" fill="{far}"/><path d="M210 300 291 201 390 298 286 265Z M848 308 950 176 1053 288 955 262Z" fill="#fffde7"/>'
                )
            if place == "forest" or "park" in words:
                for x in range(0, 1340, 63):
                    terrain.append(
                        f'<path d="M{x - 70} 594 l70 -{rng.randrange(174, 375)} L{x + 70} 594Z" fill="{near}"/>'
                    )
            terrain.append(
                f'<path d="M0 541 Q340 496 715 562 T1280 517 V720H0Z" fill="{near}"/>'
            )
    fixed = "".join(layers)
    ground = "".join(terrain)
    specks = [
        (rng.randrange(1280), rng.randrange(720), rng.uniform(0.6, 1.6))
        for _ in range(120)
    ]

    def draw(t):
        svg = [fixed]
        if not (space or pattern or night):
            for x, y, k in clouds:
                svg.append(
                    f'<path transform="translate({(x - t * 260 * k) % 1700 - 260} {y}) scale({k})" d="M0 40a34 34 0 0 1 48 -29a48 48 0 0 1 92 8a34 34 0 0 1 46 21Z" fill="#fffdf2" fill-opacity=".7"/>'
                )
        svg.append(ground)
        if road and not (space or sea or pattern):
            svg.append(
                f'<path d="M-300 644H1580" stroke="#fff0bb" stroke-width="9" stroke-dasharray="140 100" stroke-dashoffset="{t * 960}"/>'
            )
        if sea and not space:
            for x, y, k in specks[:65]:
                svg.append(
                    f'<path d="M{(x + k * 180 * t) % 1370 - 80} {y if primary in SEA else 484 + y * 0.32} h{49 * k}" stroke="white" stroke-width="4" stroke-opacity=".3"/>'
                )
        for i, (name, color) in enumerate(items):
            phase = math.tau * (t + i / 3)
            scale = 1 if len(items) == 1 else 0.78
            x = (i + 1) * 1280 / (len(items) + 1)
            y = 360
            angle = 0
            airborne = name in FLY or flight
            travel = (
                airborne
                or name in VEHICLES
                or words
                & {
                    "walk",
                    "walking",
                    "run",
                    "running",
                    "moving",
                    "drive",
                    "driving",
                    "swim",
                    "swimming",
                    "across",
                }
                or name in SEA
            )
            left = "left" in words and "right" not in words
            if travel and not words & {"standing", "parked", "still"}:
                x += (t - 0.5) * (750 if len(items) == 1 else 236) * (-1 if left else 1)
            if name in PEOPLE:
                y = 596 - 225 * scale
            elif name in VEHICLES:
                y = 568 - 125 * scale + 3 * math.sin(phase * 8)
            elif airborne or space:
                y = 319 + 53 * math.sin(phase)
                if name == "rocket":
                    y = 525 - 342 * t
                if name == "bird":
                    angle = 12 * math.cos(phase)
            elif name not in SHAPES:
                y = (393 if sea else 430) + 8 * math.sin(phase * 2)
                angle = 4 * math.sin(phase)
            if words & {"bounce", "bouncing", "jumping", "jump", "jumps", "bounces"}:
                p = (t * 3) % 1
                y = (y if name in PEOPLE else 499) - 4 * p * (1 - p) * 245
            elif name in SHAPES:
                y += 17 * math.sin(phase)
            if words & {
                "rotate",
                "rotating",
                "spin",
                "spinning",
                "rolling",
                "spins",
                "rotates",
            }:
                angle = 360 * t
            elif name in SHAPES and not words & {"still", "standing"}:
                angle = 7 * math.sin(phase)
            if not airborne and not (space or sea):
                svg.append(
                    f'<ellipse cx="{x}" cy="{603 if not pattern else 612}" rx="{(118 + min(0, (y - 350) / 4)) * scale}" ry="15" fill="#101930" fill-opacity=".2"/>'
                )
            mirror = -1 if (name in VEHICLES or name in SEA) != left else 1
            svg.append(
                f'<g transform="translate({x} {y}) rotate({angle}) scale({mirror * scale} {scale})">{subject(name, color, t, words)}</g>'
            )
        if "rain" in words or "snow" in words:
            for x, y, k in specks:
                svg.append(
                    f'<path d="M{x} {(y + t * 1200 * k) % 720} l-3 {17 if "rain" in words else 2}" stroke="white" stroke-width="4" stroke-linecap="round" stroke-opacity=".75"/>'
                )
        raw = resvg_py.svg_to_bytes(
            svg_string='<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="720">'
            + "".join(svg)
            + "</svg>"
        )
        return Image.open(BytesIO(raw)).convert("RGB")

    return draw
