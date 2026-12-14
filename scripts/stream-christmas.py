#!/usr/bin/env python3
"""Animated Christmas scene for `idm stream`: falling snow, a tree with
twinkling lights, a star, two huskies, "MERRY CHRISTMAS" across the top and a
countdown along the bottom. No dependencies.

The scene builds through December. Dec 1 is calm: a few small flakes, a bare tree,
steady captions and sleeping dogs. Each day adds snow, wind, drifts, lights and
presents, the captions start flashing and the dogs wake up. On the 24th Santa flies
over. Christmas Day is the quiet morning after. Retune the month in MILESTONES.

    python3 scripts/stream-christmas.py | ./rust-cli/target/release/idm stream -a IDM-2E8006

Each tick renders a full 64x64 frame and emits it as a `raw` line; idm sends
only the pixels that changed, so the static tree/ground cost nothing after the
first frame. Start-up sends ~700 pixels once; after that it's ~50-100 per frame.

--png-dir DIR also saves each frame as a PNG (needs Pillow) for previewing.
--gif OUT.gif writes a seamless looping GIF instead, for `idm gif upload`.
  The countdown in a GIF is fixed when it is generated, so regenerate it daily
  (streaming recomputes it every frame).
--month-sheet OUT.png previews Dec 1-25 side by side (needs Pillow).
--flakes N overrides the day's flake count.
--no-text drops the captions; --date YYYY-MM-DD fakes "today" for testing.
"""
import argparse
import datetime
import math
import random
import sys
import time
from dataclasses import dataclass

S = 64
SKY = (4, 6, 22)
SNOW = (235, 240, 255)
SNOW_SHADE = (150, 165, 200)
TREE = (20, 110, 40)
TREE_DARK = (10, 70, 25)
TRUNK = (90, 50, 20)
LIGHT_COLORS = [(255, 40, 40), (255, 190, 40), (60, 140, 255), (255, 80, 200), (80, 255, 120)]
TEXT_ROW = 58
CX = 32
TIERS = [(13, 24, 9), (21, 35, 14), (30, 50, 19)]  # (top_y, bottom_y, half_width_at_bottom)


@dataclass(frozen=True)
class Opts:
    loop: int = 64
    fps: float = 8
    no_text: bool = False
    static_text: bool = False
    flakes: int | None = None


def tier_width(top, bottom, hw, y):
    return round(hw * (y - top + 1) / (bottom - top + 1))


@dataclass(frozen=True)
class Flake:
    x0: int
    y0: int
    v: float      # px per frame: a whole number of screen heights per loop
    phase: float
    shape: str    # "dot" | "square" | "plus"
    wind: int     # screen widths blown sideways per loop (0 or 1)


FLAKE_SHAPES = {
    "dot": [(0, 0)],
    "square": [(0, 0), (1, 0), (0, 1), (1, 1)],
    "plus": [(0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)],
}


def make_flakes(state, opts, rng):
    count = opts.flakes if opts.flakes is not None else state.flake_count
    n_big = round(count * state.big_share)
    n_wind = round(count * state.wind_share)
    flakes = []
    for k in range(count):
        big = k >= count - n_big
        shape = ("square", "plus")[k % 2] if big else "dot"
        laps = 1 if big or opts.loop == 32 else rng.choice((1, 1, 2))
        flakes.append(Flake(rng.randrange(S), rng.randrange(S), laps * S / opts.loop,
                            rng.uniform(0, math.tau), shape, 1 if k < n_wind else 0))
    return flakes


def light_positions():
    """Fairy-light positions: zig-zag garlands across each tier."""
    lights = []
    for top, bottom, hw in TIERS:
        for frac in (0.45, 0.85):
            y = round(top + frac * (bottom - top))
            w = tier_width(top, bottom, hw, y)
            for x in range(CX - w + 1, CX + w, 4):
                lights.append((x, y + ((x // 4) % 2)))
    return lights


N_LIGHTS = len(light_positions())

# ---- how the scene builds through December ----------------------------------
# Day numbers where things start or change. Edit these to retune the month.
MILESTONES = {
    "lights_start": 3,     # first light comes on; all are on by the 24th
    "twinkle_start": 6,    # lights start to blink, more each day
    "sway_start": 8,       # flakes sway more widely
    "big_flakes": 10,      # bigger flakes start mixing in
    "star_pulse": 12,      # star stops glowing dimly and pulses
    "wind_start": 16,      # flakes start blowing sideways across the screen
    "dogs_sit": 8,         # huskies wake up and sit
    "dogs_alert": 18,      # ears up, faster wags
    "flash": 11,           # captions start flashing red / green
    "flash_fast": 18,      # flashing speeds up and "!" returns to the title
}
PRESENT_DAYS = (5, 7, 10, 12, 15, 17, 20, 22)  # a new present appears on each


def ramp(day, start, end):
    """0 before `start`, rising evenly to 1 at `end` (already above 0 on `start`)."""
    return min(1.0, max(0.0, (day - start + 1) / (end - start + 1)))


@dataclass(frozen=True)
class DayState:
    day: int              # 1..25 (out-of-season dates map to 1)
    date: datetime.date   # the real (or --date) date, for the countdown text
    intensity: float      # 0..1 across days 1-24
    flake_count: int
    big_share: float      # fraction of flakes that are big (2x2 or plus)
    sway: float           # side-to-side sway amplitude in px
    wind_share: float     # fraction of flakes that blow a full screen width per loop
    ground_rise: int      # rows the snowbank rises, 0..5
    lights_on: int        # the first N lights of LIGHT_ORDER are lit
    twinkle: float        # 0 = steady, 1 = full blinking
    star: str             # "dim" | "pulse" | "glow"
    presents: int         # 0..8
    dogs: str             # "sleep" | "sit" | "alert" | "bounce"
    santa: bool
    title: str
    countdown: str
    caption_mode: str     # "steady" | "flash" | "fast" | "gold"


def day_state(date):
    m = MILESTONES
    countdown = countdown_text(date)
    if date.month == 12 and date.day == 25:
        # The quiet morning after: everything built up stays, the motion settles.
        return DayState(day=25, date=date, intensity=1.0, flake_count=20, big_share=0.2, sway=1.2,
                        wind_share=0.0, ground_rise=5, lights_on=N_LIGHTS, twinkle=0.3, star="glow",
                        presents=len(PRESENT_DAYS), dogs="sleep", santa=False, title="MERRY CHRISTMAS!",
                        countdown=countdown, caption_mode="gold")
    d = date.day if date.month == 12 and date.day <= 24 else 1
    i = (d - 1) / 23
    if d < m["dogs_sit"]:
        dogs = "sleep"
    elif d < m["dogs_alert"]:
        dogs = "sit"
    elif d < 24:
        dogs = "alert"
    else:
        dogs = "bounce"
    if d < m["flash"]:
        caption_mode = "steady"
    elif d < m["flash_fast"]:
        caption_mode = "flash"
    else:
        caption_mode = "fast"
    return DayState(
        day=d, date=date, intensity=i,
        flake_count=round(8 + 52 * i),
        big_share=0.35 * ramp(d, m["big_flakes"], 24),
        sway=1.2 + 2.8 * ramp(d, m["sway_start"], 24),
        wind_share=ramp(d, m["wind_start"], 24),
        ground_rise=round(5 * i),
        lights_on=round(N_LIGHTS * ramp(d, m["lights_start"], 24)),
        twinkle=ramp(d, m["twinkle_start"], 24),
        star="dim" if d < m["star_pulse"] else "pulse",
        presents=sum(1 for p in PRESENT_DAYS if p <= d),
        dogs=dogs,
        santa=d == 24,
        title="MERRY CHRISTMAS!" if d >= m["flash_fast"] else "MERRY CHRISTMAS",
        countdown=countdown,
        caption_mode=caption_mode,
    )


@dataclass
class Scene:
    opts: Opts
    state: DayState
    base: list
    ground_top: list
    flakes: list
    lights: list
    light_phase: list
    light_color: list
    light_rate: list
    dogs: list
    present_boxes: list   # (x0, y0, x1, y1) inclusive, in appearance order


# The order lights switch on through the month: shuffled so they spread over the
# tree, and fixed so a light lit yesterday is still lit today.
LIGHT_ORDER = list(range(N_LIGHTS))
random.Random(25).shuffle(LIGHT_ORDER)


def out(line):
    try:
        sys.stdout.write(line + "\n")
        sys.stdout.flush()
    except BrokenPipeError:  # idm exited
        sys.stderr.close()
        sys.exit(0)


def put(layer, x, y, c):
    if 0 <= x < S and 0 <= y < S:
        layer[y][x] = c


def wave(n, cycles, loop, phase=0.0):
    """Sine that completes a whole number of cycles per loop."""
    return math.sin(math.tau * cycles * n / loop + phase)


def build_scene(state, opts):
    """Draw the static base layer and precompute everything that animates.

    Everything that moves repeats every `opts.loop` frames, so --gif loops
    seamlessly and the stream can run forever. A flake falls a whole number of
    screen heights per loop (1 or 2 laps, 1 lap only at loop 32), so each one
    returns exactly to its start.
    """
    rng = random.Random(25)
    loop = opts.loop
    base = [[SKY] * S for _ in range(S)]

    # Tree: three stacked triangles, darker right edge for a bit of depth. Drawn
    # before the ground so the rising snow buries the trunk.
    for top, bottom, hw in TIERS:
        for y in range(top, bottom + 1):
            w = tier_width(top, bottom, hw, y)
            for x in range(CX - w, CX + w + 1):
                put(base, x, y, TREE_DARK if x > CX + w - 2 else TREE)
    for y in range(51, 58):
        for x in range(CX - 2, CX + 3):
            put(base, x, y, TRUNK)

    # Ground: gently uneven snow bank that deepens through the month. With captions
    # on, rows 57+ are always plain snow so the countdown text has a clean background.
    ground_top = [57 + round(1.2 * math.sin(x / 7) + 0.8 * math.sin(x / 3 + 1)) for x in range(S)]
    if not opts.no_text:
        ground_top = [min(g, TEXT_ROW - 1) for g in ground_top]
    ground_top = [g - state.ground_rise for g in ground_top]
    for x in range(S):
        for y in range(ground_top[x], S):
            speckle = rng.random() <= 0.15 and (opts.no_text or y < TEXT_ROW - 1)
            put(base, x, y, SNOW_SHADE if speckle and y != ground_top[x] else SNOW)

    present_boxes = place_presents(base, ground_top, state.presents)

    lights = light_positions()
    light_rng = random.Random(26)  # separate, so the deepening ground can't reshuffle the lights
    light_phase = [light_rng.random() * math.tau for _ in lights]
    light_color = [light_rng.choice(LIGHT_COLORS) for _ in lights]
    flakes = make_flakes(state, opts, rng)
    if state.day == 25:
        rates = (1,)
    elif state.twinkle < 0.5:
        rates = (1, 2)
    else:
        rates = (2, 3, 4)
    light_rate = [rng.choice(rates) for _ in lights]
    dogs = place_dogs(ground_top)
    return Scene(opts, state, base, ground_top, flakes, lights, light_phase, light_color, light_rate, dogs,
                 present_boxes)


# ---- presents ---------------------------------------------------------------
P_RED, P_GOLD, P_BLUE, P_WHITE = (200, 30, 40), (255, 210, 60), (40, 90, 220), (230, 230, 240)
P_PURPLE, P_GREEN = (130, 40, 180), (30, 150, 60)
# In the order they appear (one per PRESENT_DAYS entry). All sit within x 14-51,
# clear of the huskies. `on` is None for the snow, or the index of the present
# underneath.
PRESENTS = [  # (x0, w, h, body, ribbon, on)
    (19, 7, 5, P_RED, P_GOLD, None),
    (40, 6, 4, P_BLUE, P_WHITE, None),
    (26, 5, 4, P_GREEN, P_RED, None),
    (46, 5, 6, P_PURPLE, P_GOLD, None),
    (20, 5, 3, P_GOLD, P_RED, 0),
    (35, 5, 5, P_WHITE, P_RED, None),
    (41, 4, 3, P_RED, P_WHITE, 1),
    (15, 4, 4, P_BLUE, P_GOLD, None),
]


def place_presents(base, ground_top, count):
    """Draw the first `count` presents into `base`; return their boxes."""
    boxes = []
    for x0, w, h, body, ribbon, on in PRESENTS[:count]:
        floor = max(ground_top[x0:x0 + w]) if on is None else boxes[on][1]
        y0 = floor - h
        for y in range(y0, floor):
            for x in range(x0, x0 + w):
                put(base, x, y, ribbon if x == x0 + w // 2 or y == y0 + h // 2 else body)
        boxes.append((x0, y0, x0 + w - 1, floor - 1))
    return boxes


# ---- huskies ----------------------------------------------------------------
# Sprites face right. "#" dark fur, "." white fur, "e" eye, "a"/"b" tail positions
# that alternate for the wag. In the sleeping sprites "b" marks the back rising as
# they breathe.
HUSKY_BIG_SIT = [
    "     # #  ",
    "     ###  ",
    "aa   .e.. ",
    "ab  ##...#",
    "b#####..  ",
    " ######.  ",
    " ######.  ",
    " #.. #..  ",
]
HUSKY_SMALL_SIT = [
    "    # # ",
    "    ### ",
    "aa  .e..",
    "ab ##..#",
    "b####.  ",
    " ####.  ",
    " #.##.  ",
]
HUSKY_BIG_SLEEP = [
    "   bbb    ",
    "  ####  # ",
    " ##### ###",
    "######.#..",
    "#.....#...",
    " ######## ",
]
HUSKY_SMALL_SLEEP = [
    "  bbb   ",
    " ###  # ",
    "#### ###",
    "####.#..",
    "#....#..",
    " ###### ",
]
FUR_DARK = (62, 64, 78)  # pure black would vanish into the night sky
FUR_WHITE = (210, 215, 230)
EYE_YELLOW = (255, 210, 40)
EYE_BROWN = (170, 100, 40)


@dataclass(frozen=True)
class Dog:
    name: str
    x: int          # left edge
    width: int
    floor: int      # row just below the dog: the snow surface
    eye_color: tuple
    sit: list
    sleep: list
    facing: int     # +1 = right, -1 = left
    eye: tuple      # (x, y) of the eye in the sitting pose


def sprite_pixels(sprite, facing):
    """Yield (col, row, char) for non-blank cells, mirrored when facing left."""
    w = len(sprite[0])
    for r, line in enumerate(sprite):
        for c, ch in enumerate(line):
            if ch != " ":
                yield (c if facing > 0 else w - 1 - c), r, ch


def place_dogs(ground_top):
    dogs = []
    for name, x, eye_color, sit, sleep, facing in [
            ("big", 2, EYE_YELLOW, HUSKY_BIG_SIT, HUSKY_BIG_SLEEP, 1),
            ("small", 53, EYE_BROWN, HUSKY_SMALL_SIT, HUSKY_SMALL_SLEEP, -1)]:
        w = len(sit[0])
        floor = min(ground_top[x:x + w])
        top = floor - len(sit)
        col, row = next((c, r) for c, r, ch in sprite_pixels(sit, facing) if ch == "e")
        dogs.append(Dog(name, x, w, floor, eye_color, sit, sleep, facing, (x + col, top + row)))
    return dogs


def dog_facing(scene, dog, n):
    """Dogs face the tree, except on Christmas Eve, when they turn to watch Santa."""
    if not scene.state.santa:
        return dog.facing
    return 1 if santa_x(scene, n) + SANTA_W // 2 > dog.x + dog.width // 2 else -1


def draw_dogs(scene, f, n):
    loop, mood = scene.opts.loop, scene.state.dogs
    for dog in scene.dogs:
        if mood == "sleep":
            sprite, lift = dog.sleep, 0
            show = "b" if wave(n, 2, loop, 0.5) > 0 else ""
        else:
            sprite = dog.sit
            wag = {"sit": 4, "alert": 8, "bounce": 8}[mood]
            show = "a" if wave(n, wag, loop, 0.5) >= 0 else "b"  # phase keeps n=0 off a zero crossing
            lift = round(2 * abs(wave(n, 4, loop))) if mood == "bounce" else 0
        top = dog.floor - len(sprite) - lift
        for c, r, ch in sprite_pixels(sprite, dog_facing(scene, dog, n)):
            if ch in "ab":
                if ch != show:
                    continue
                color = FUR_DARK
            else:
                color = {"#": FUR_DARK, ".": FUR_WHITE, "e": dog.eye_color}[ch]
            put(f, dog.x + c, top + r, color)


def render(scene, n):
    loop = scene.opts.loop
    f = [row[:] for row in scene.base]
    # Lights: the first `lights_on` in LIGHT_ORDER are lit. Each blinks at its own
    # rate; with twinkle 0 they never go out.
    off_below = -1 + 0.8 * scene.state.twinkle
    for i in LIGHT_ORDER[:scene.state.lights_on]:
        x, y = scene.lights[i]
        if any(x0 <= x <= x1 and y0 <= y <= y1 for x0, y0, x1, y1 in scene.present_boxes):
            continue  # behind a present
        if wave(n, scene.light_rate[i], loop, scene.light_phase[i]) >= off_below:
            put(f, x, y, scene.light_color[i])
    # Star: a dim steady glow early, then a plus shape that pulses between gold and
    # white in three steps, and a calm bright glow on Christmas Day.
    plus = [(0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)]
    if scene.state.star == "pulse":
        glow = round((wave(n, 4, loop) + 1) / 2 * 2) / 2
        star = tuple(int(a + (b - a) * glow) for a, b in zip((255, 180, 0), (255, 255, 200)))
    else:
        glow = 0
        star = (150, 110, 20) if scene.state.star == "dim" else CAPTION_GOLD
    for dx, dy in plus:
        put(f, CX + dx, 11 + dy, star)
    if glow > 0.6:
        for dx, dy in [(2, 0), (-2, 0), (0, -2)]:
            put(f, CX + dx, 11 + dy, (255, 230, 120))
    # Snow: falls with a sway that grows through the month; windy flakes also blow a
    # whole screen width per loop. Hidden once below the snow line.
    top_clear = 0 if scene.opts.no_text else 7  # keep flakes out of the caption rows
    sway = scene.state.sway
    for fl in scene.flakes:
        x = round(fl.x0 + fl.wind * S * n / loop + wave(n, 2, loop, fl.phase) * sway)
        y = int(fl.y0 + fl.v * n) % S
        for dx, dy in FLAKE_SHAPES[fl.shape]:
            px, py = (x + dx) % S, y + dy
            if top_clear <= py < scene.ground_top[px]:
                put(f, px, py, SNOW)
    draw_dogs(scene, f, n)
    draw_santa(scene, f, n)
    draw_captions(scene, f, n)
    return f


# ---- Santa (Christmas Eve only) --------------------------------------------
# Flies left to right, reindeer in front. "r" suit, "w" white, "k" face, "g" sleigh,
# "b" reindeer, "~" reins, "n" Rudolph's nose.
SANTA = [
    "  w         b   b   ",
    " rr         bb  bb  ",
    " kwr        bbb bbbn",
    "grrrg~~~~~~bbbbbbbb ",
    "ggggg      b b b b  ",
    "g   g               ",
]
SANTA_W = len(SANTA[0])
SANTA_RED = (200, 20, 30)
SANTA_COLORS = {"r": SANTA_RED, "w": (255, 255, 255), "k": (255, 200, 160), "g": (230, 170, 40),
                "b": (140, 80, 30), "~": (100, 60, 30)}
NOSE_ON, NOSE_OFF = (255, 30, 30), (120, 20, 20)


def santa_x(scene, n):
    """Off-screen left at n=0 and off-screen right at n=loop, so the loop is seamless."""
    return -SANTA_W + round((S + SANTA_W) * (n % scene.opts.loop) / scene.opts.loop)


def draw_santa(scene, f, n):
    if not scene.state.santa:
        return
    loop = scene.opts.loop
    x0, y0 = santa_x(scene, n), 8 + round(wave(n, 1, loop))
    nose = NOSE_ON if wave(n, 8, loop, 0.5) >= 0 else NOSE_OFF
    for r, line in enumerate(SANTA):
        for c, ch in enumerate(line):
            if ch != " " and y0 + r >= 7:  # never into the title rows
                put(f, x0 + c, y0 + r, nose if ch == "n" else SANTA_COLORS[ch])


# ---- captions --------------------------------------------------------------
# 3x5 pixel font: each glyph is 5 rows of 3 bits ("1" = lit).
FONT = {
    "A": "010101111101101", "C": "011100100100011", "D": "110101101101110",
    "E": "111100110100111", "G": "011100101101011", "H": "101101111101101",
    "I": "111010010010111", "M": "101111111101101", "N": "110101101101101",
    "O": "010101101101010", "R": "110101110101101", "S": "011100010001110",
    "T": "111010010010010", "Y": "101101010010010", "W": "101101111111101",
    "!": "010010010000010", "'": "010010000000000", " ": "000000000000000",
    "0": "111101101101111", "1": "010110010010111", "2": "110001010100111",
    "3": "110001010001110", "4": "101101111001001", "5": "111100110001110",
    "6": "011100111101111", "7": "111001010010010", "8": "111101111101111",
    "9": "111101111001110", "L": "100100100100111", "F": "111100110100100",
}
CAPTION_RED = (235, 40, 50)
CAPTION_GREEN = (70, 220, 100)
CAPTION_GOLD = (255, 200, 60)
# Darker versions for the countdown: bright green and gold vanish against the snow.
ON_SNOW = {CAPTION_RED: CAPTION_RED, CAPTION_GREEN: (0, 130, 45), CAPTION_GOLD: (200, 110, 0)}


def text_width(text):
    return len(text) * 4 - 1


def draw_text(layer, text, y, color):
    """Draw centred text; `color` may be a function of the character index."""
    x0 = (S - text_width(text)) // 2
    for i, ch in enumerate(text.upper()):
        bits = FONT.get(ch, FONT[" "])
        c = color(i) if callable(color) else color
        for row in range(5):
            for col in range(3):
                if bits[row * 3 + col] == "1":
                    put(layer, x0 + i * 4 + col, y + row, c)


def check_fits(text):
    if text_width(text) > S:
        raise ValueError(f"caption {text!r} is {text_width(text)} px wide, more than {S}")


def countdown_text(today):
    xmas = datetime.date(today.year, 12, 25)
    if today > xmas:
        xmas = datetime.date(today.year + 1, 12, 25)
    days = (xmas - today).days
    if days == 0:
        return "IT'S TODAY!"
    if days == 1:
        return "SANTA TONIGHT!"
    if days == 2:
        return "ONLY 2 DAYS!!"
    if days <= 7:
        return f"ONLY {days} DAYS!"
    if days <= 14:
        return f"{days} DAYS LEFT!"
    return f"{days} DAYS TO GO"


def caption_colors(scene, n):
    """(title color, countdown color) for frame n; the countdown color is already darkened for snow.

    Flashing lines swap red / green every `flip` frames, the countdown half a flip
    after the title. Every loop length holds an even number of flips, so GIFs stay
    seamless.
    """
    mode = scene.state.caption_mode
    if mode == "gold":
        return CAPTION_GOLD, ON_SNOW[CAPTION_GOLD]
    colors = (CAPTION_RED, CAPTION_GREEN)
    if mode == "steady" or scene.opts.static_text:
        return colors[0], ON_SNOW[colors[1]]
    flip = 16 if scene.opts.loop == 128 else 8
    if mode == "fast":
        flip //= 2
    return colors[n // flip % 2], ON_SNOW[colors[(n + flip // 2) // flip % 2]]


def draw_captions(scene, f, n):
    if scene.opts.no_text:
        return
    title_color, count_color = caption_colors(scene, n)
    for text in (scene.state.title, scene.state.countdown):
        check_fits(text)
    draw_text(f, scene.state.title, 1, title_color)
    draw_text(f, scene.state.countdown, TEXT_ROW, count_color)


def to_bytes(frame):
    return bytes(c for row in frame for px in row for c in px)


def scene_for(scene, today):
    """The scene for `today`: the same one, or a fresh one once the date has changed."""
    return scene if scene.state.date == today else build_scene(day_state(today), scene.opts)


def month_sheet(opts, year, path):
    """Save one frame of each of Dec 1-25 in a labelled 5x5 grid, for previewing the month."""
    from PIL import Image
    scale, label_h = 3, 10
    tile_w, tile_h = S * scale, S * scale + label_h
    sheet = Image.new("RGB", (5 * tile_w, 5 * tile_h), SKY)
    for k in range(25):
        sc = build_scene(day_state(datetime.date(year, 12, k + 1)), opts)
        frame = Image.frombytes("RGB", (S, S), to_bytes(render(sc, opts.loop // 2)))
        x0, y0 = (k % 5) * tile_w, (k // 5) * tile_h
        sheet.paste(frame.resize((tile_w, S * scale), Image.NEAREST), (x0, y0))
        label = f"DEC {k + 1}"
        lx = x0 + (tile_w - text_width(label) * 2) // 2
        for i, ch in enumerate(label):
            bits = FONT[ch]
            for row in range(5):
                for col in range(3):
                    if bits[row * 3 + col] == "1":
                        for dx in range(2):
                            for dy in range(2):
                                sheet.putpixel((lx + (i * 4 + col) * 2 + dx, y0 + S * scale + row * 2 + dy), SNOW)
    sheet.save(path)


def parse_args(argv):
    p = argparse.ArgumentParser()
    p.add_argument("--fps", type=float, default=None,
                   help="frame rate (default 16 for --gif, 8 with --loop 32 or 64; 5 streaming)")
    p.add_argument("--flakes", type=int, default=None, help="number of snowflakes (default: grows through December)")
    p.add_argument("--seconds", type=float, default=0, help="stop after N seconds (0 = forever)")
    p.add_argument("--frames", type=int, default=0, help="stop after N frames (0 = forever)")
    p.add_argument("--png-dir", help="also save frames as PNGs here (preview, needs Pillow)")
    p.add_argument("--gif", help="write one seamless looping GIF here and exit (needs Pillow)")
    p.add_argument("--month-sheet", help="write a PNG with one frame of each of Dec 1-25 and exit (needs Pillow)")
    p.add_argument("--loop", type=int, choices=(32, 64, 128), default=None,
                   help="frames per loop (default 128 for --gif, 64 streaming; 32 and 64 make smaller GIFs)")
    p.add_argument("--no-text", action="store_true", help="no MERRY CHRISTMAS / countdown captions")
    p.add_argument("--static-text", action="store_true", help="captions keep one color instead of flashing")
    p.add_argument("--date", type=datetime.date.fromisoformat, help="pretend today is YYYY-MM-DD")
    args = p.parse_args(argv)
    # GIFs default to the long, smooth loop. Streaming can't keep up with 16 fps over
    # Bluetooth, so it keeps the shorter loop at 5 fps.
    offline = bool(args.gif or args.month_sheet)
    if args.loop is None:
        args.loop = 128 if offline else 64
    if args.fps is None:
        args.fps = (16 if args.loop == 128 else 8) if offline else 5
    return args


def main(argv=None):
    args = parse_args(argv)
    opts = Opts(loop=args.loop, fps=args.fps, no_text=args.no_text, static_text=args.static_text, flakes=args.flakes)
    if args.month_sheet:
        month_sheet(opts, (args.date or datetime.date.today()).year, args.month_sheet)
        print(f"wrote {args.month_sheet}", file=sys.stderr)
        return
    sc = build_scene(day_state(args.date or datetime.date.today()), opts)

    if args.gif or args.png_dir:
        from pathlib import Path
        from PIL import Image

    if args.gif:
        imgs = [Image.frombytes("RGB", (S, S), to_bytes(render(sc, n))) for n in range(opts.loop)]
        imgs[0].save(args.gif, save_all=True, append_images=imgs[1:],
                     duration=round(1000 / args.fps), loop=0, optimize=False)
        kb = round(Path(args.gif).stat().st_size / 1024)
        print(f"wrote {args.gif}: {opts.loop} frames at {args.fps} fps, {kb} KB", file=sys.stderr)
        return

    if args.png_dir:
        Path(args.png_dir).mkdir(parents=True, exist_ok=True)

    # One fill command paints the sky, so the first frame only sends non-sky pixels.
    out("fill %02x%02x%02x" % SKY)

    dt = 1 / args.fps
    start = time.time()
    n = 0
    while True:
        if not args.date:
            sc = scene_for(sc, datetime.date.today())  # roll over to the next day at midnight
        frame = to_bytes(render(sc, n))
        out("raw " + frame.hex())
        if args.png_dir:
            img = Image.frombytes("RGB", (S, S), frame)
            img.resize((S * 6, S * 6), Image.NEAREST).save(f"{args.png_dir}/frame_{n:03d}.png")
        n += 1
        if (args.frames and n >= args.frames) or (args.seconds and time.time() - start >= args.seconds):
            break
        # Pace to the target fps; if idm is slower the pipe blocks us anyway.
        time.sleep(max(0, start + n * dt - time.time()))


if __name__ == "__main__":
    main()
