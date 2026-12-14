# Christmas Advent Progression Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make `scripts/stream-christmas.py` build from a calm Dec 1 to a snowstorm-and-Santa Dec 24, settle into a quiet Dec 25, and add two huskies and a `--month-sheet` preview.

**Architecture:** One script. A pure `day_state(date) -> DayState` turns the date into every knob, using an intensity ramp plus a milestone table at the top of the file. `build_scene(state, opts) -> Scene` draws the static base layer and precomputes flakes, lights, presents and dogs. `render(scene, n) -> frame` draws frame `n`. Today's module-level globals and top-level `args` move into these, so the module can be imported for tests.

**Tech Stack:** Python 3.14 stdlib, Pillow (only for `--gif`, `--png-dir`, `--month-sheet`), pytest for tests.

**Spec:** `docs/superpowers/specs/2026-12-14-christmas-advent-progression-design.md`

## Global Constraints

- Canvas is 64x64 (`S = 64`). Font is 3x5, 4 px per char, so captions are at most 16 chars / 63 px wide.
- Single file `scripts/stream-christmas.py`, stdlib only. Pillow is imported lazily, only for `--gif` / `--png-dir` / `--month-sheet`.
- Seamless loop: for every day and every `--loop` in (32, 64, 128), `render(scene, LOOP) == render(scene, 0)`.
- Lights and presents are monotonic: everything lit or placed on day d is identical on day d+1 (days 1-24, and 24 -> 25).
- Before Dec 1 and from Dec 26: identical to Dec 1, except the countdown text counts to next Christmas.
- Dec 25: day-24 accumulation (snow depth, all presents, all lights), calm motion, dogs asleep, no Santa, steady gold captions.
- Stream mode keeps working. Its pixel cost is not a constraint.
- Day-24 GIF at the default `--loop 64` should be about 150 KB or less. Cut flakes first.
- Work on a new branch `feat/advent-progression`, created from `fix/stream-pixel-batching` (it has the latest script changes, including the uncommitted removal of the countdown "!", which gets committed in Task 1).

## Review Focus

1. **The seam on every day and loop length.** A GIF that jumps at the loop point is the anti-goal. Task 1 adds `test_loop_is_seamless` parametrized over days 1, 8, 12, 18, 24, 25 and Nov 15 and all three loops. Every later task re-runs it.
2. **Out-of-season dates** (Nov 30, Dec 26, Dec 31, Jan 1). People will run it with no `--date` in January. They should get the Dec 1 look and a countdown under 16 chars (`358 DAYS TO GO`). Covered by `test_out_of_season_is_calm` and `test_countdown_out_of_season` in Tasks 2 and 3.
3. **Overlap between sprites.** A present covering a husky, Santa drawn over the captions, or flakes drawn on top of dogs. Task 6 adds `test_presents_clear_of_dogs`, Task 7 adds `test_santa_below_title`, and Task 5 adds `test_dogs_drawn_over_snow`.
4. **`--flakes`, `--no-text` and `--static-text` still mean what they did.** `--flakes 0` gives no snow. `--no-text` gives no captions and lets the ground speckle extend to the bottom. `--static-text` gives no flashing on any day. Covered in Tasks 3 and 4.
5. **Day-24 GIF size.** A 300 KB GIF makes the morning upload slow. Task 8's verification step prints and checks the size.

---

## Shared data shapes (defined in Task 1/2, used everywhere)

```python
@dataclass(frozen=True)
class Opts:            # from argparse
    loop: int = 64
    fps: float = 8
    no_text: bool = False
    static_text: bool = False
    flakes: int | None = None   # override for state.flake_count

@dataclass(frozen=True)
class DayState:
    day: int              # 1..25 (out-of-season dates map to 1)
    date: datetime.date   # the real (or --date) date, for countdown text
    intensity: float      # 0..1, days 1->24; 25 uses its own calm values below
    flake_count: int
    big_share: float      # fraction of flakes that are big (2x2 or plus)
    sway: float           # side-to-side sway amplitude in px
    wind_share: float     # fraction of flakes that blow sideways a full width per loop
    ground_rise: int      # rows the snowbank rises above today's level, 0..5
    lights_on: int        # number of lights lit (first N of the fixed shuffled order)
    twinkle: float        # 0 = steady, 1 = today's blinking
    star: str             # "dim" | "pulse" | "glow"
    presents: int         # 0..8
    dogs: str             # "sleep" | "sit" | "alert" | "bounce"
    santa: bool
    title: str            # "MERRY CHRISTMAS" or "MERRY CHRISTMAS!"
    countdown: str
    caption_mode: str     # "steady" | "flash" | "fast" | "gold"
```

`Scene` (Task 1) holds `opts`, `state`, `base` (64x64 list of RGB tuples), `ground_top: list[int]`, `flakes`, `lights`, `light_phase`, `light_rate`, `light_color`, and later the dog and present placements. `render(scene, n) -> list[list[tuple]]`.

---

### Task 1: Make the script importable and add the seam test

**Files:**
- Modify: `scripts/stream-christmas.py` (whole file restructure, no behavior change)
- Modify: `.gitignore` (add `__pycache__/`)
- Create: `scripts/tests/conftest.py`, `scripts/tests/test_christmas.py`

**Interfaces:**
- Produces: `Opts`, `build_scene(state: DayState, opts: Opts) -> Scene`, `render(scene: Scene, n: int) -> list[list[tuple[int,int,int]]]`, `to_bytes(frame) -> bytes`, `main(argv: list[str] | None = None) -> None`. Until Task 2 lands, `DayState` can be a placeholder that holds only `date`. Task 2 replaces it.
- `conftest.py` exposes a `xmas` fixture: the module loaded with `importlib.util.spec_from_file_location("xmas", <path to stream-christmas.py>)`.

- [ ] **Step 1:** `git switch -c feat/advent-progression`, then commit the pending `scripts/stream-christmas.py` change ("drop ! from countdown") on its own. Write the baseline first: `python3 scripts/stream-christmas.py --gif /tmp/claude-1000/s/593111895140/scratchpad/before.gif --date 2026-12-14`.
- [ ] **Step 2: Write the failing tests**

```python
@pytest.mark.parametrize("loop", [32, 64, 128])
@pytest.mark.parametrize("date", ["2026-11-15", "2026-12-01", "2026-12-08", "2026-12-12",
                                  "2026-12-18", "2026-12-24", "2026-12-25"])
def test_loop_is_seamless(xmas, loop, date):
    scene = xmas.build_scene(xmas.day_state(datetime.date.fromisoformat(date)), xmas.Opts(loop=loop))
    assert xmas.render(scene, loop) == xmas.render(scene, 0)

def test_import_has_no_side_effects(xmas, capsys):
    assert capsys.readouterr().out == ""
```

- [ ] **Step 3: Run** `python3 -m pytest scripts/tests -q`. Expected: FAIL (`build_scene` / `day_state` missing).
- [ ] **Step 4: Restructure.** Move argparse into `main(argv)`. Move scene construction into `build_scene` and frame drawing into `render`, replacing module globals (`args`, `LOOP`, `base`, `flakes`, ...) with `scene` fields. `wave(n, cycles, loop, phase=0.0)` takes the loop explicitly. Keep one `random.Random(25)` per `build_scene` call so output is deterministic. Add `if __name__ == "__main__": main()`. Add a temporary `day_state(date)` that returns a placeholder holding the date.
Stream mode builds its scene once at start-up from `day_state(today)`. That's fine, because the day rarely changes mid-run.
- [ ] **Step 5: Run** the tests, expecting PASS. Then confirm there's no visual change: regenerate as `after.gif` with the same command, and run `cmp before.gif after.gif` in the scratchpad. Expected: identical.
- [ ] **Step 6: Commit** `refactor(christmas): make scene importable, add seamless-loop test`

### Task 2: `day_state` and the milestone table

**Files:** Modify `scripts/stream-christmas.py`. Test: `scripts/tests/test_christmas.py`.

**Interfaces:**
- Produces: `DayState` (shape above), `day_state(date: datetime.date) -> DayState`, `ramp(day: int, start: int, end: int) -> float`, which returns 0 before `start`, `(day - start + 1) / (end - start + 1)` within, and 1 after `end`. `MILESTONES` is a dict near the top of the file.

Values, with day d in 1..24, `i = (d - 1) / 23`:

| Field | Days 1-24 | Day 25 |
|---|---|---|
| flake_count | `round(8 + 52 * i)` | 20 |
| big_share | `0.35 * ramp(d, 10, 24)` | 0.2 |
| sway | `1.2 + 2.8 * ramp(d, 8, 24)` | 1.2 |
| wind_share | `ramp(d, 16, 24)` | 0 |
| ground_rise | `round(5 * i)` | 5 |
| lights_on | `round(N_LIGHTS * ramp(d, 3, 24))` | N_LIGHTS |
| twinkle | `ramp(d, 6, 24)` | 0.3 |
| star | "dim" if d < 12 else "pulse" | "glow" |
| presents | count of `PRESENT_DAYS = (5, 7, 10, 12, 15, 17, 20, 22)` that are <= d | 8 |
| dogs | sleep 1-7, sit 8-17, alert 18-23, bounce 24 | "sleep" |
| santa | d == 24 | False |
| title | "!" when d >= 18 | "MERRY CHRISTMAS!" |
| caption_mode | steady 1-10, flash 11-17, fast 18-24 | "gold" |

`MILESTONES` holds the day numbers above (3, 5..., 6, 8, 10, 12, 16, 18, 24). `N_LIGHTS` is the count of today's garland positions. Compute it from the tier geometry at module level so `day_state` doesn't need a scene.

- [ ] **Step 1: Write the failing tests**

```python
D = lambda s: xmas.day_state(datetime.date.fromisoformat(s))

def test_day1_is_calm(xmas):
    s = D("2026-12-01")
    assert (s.flake_count, s.big_share, s.wind_share, s.lights_on, s.presents, s.dogs, s.santa) == (8, 0, 0, 0, 0, "sleep", False)
    assert s.caption_mode == "steady" and s.title == "MERRY CHRISTMAS"

def test_day24_is_peak(xmas):
    s = D("2026-12-24")
    assert (s.flake_count, s.ground_rise, s.lights_on, s.presents, s.dogs, s.santa) == (60, 5, xmas.N_LIGHTS, 8, "bounce", True)

def test_day25_is_calm_but_full(xmas):
    s = D("2026-12-25")
    assert (s.ground_rise, s.lights_on, s.presents, s.dogs, s.santa, s.wind_share, s.caption_mode) == (5, xmas.N_LIGHTS, 8, "sleep", False, 0, "gold")

def test_accumulation_is_monotonic(xmas):
    days = [D(f"2026-12-{d:02d}") for d in range(1, 26)]
    for a, b in zip(days, days[1:]):
        assert b.lights_on >= a.lights_on and b.presents >= a.presents and b.ground_rise >= a.ground_rise

@pytest.mark.parametrize("date", ["2026-11-30", "2026-12-26", "2026-12-31", "2027-01-01"])
def test_out_of_season_is_calm(xmas, date):
    s, d1 = D(date), D("2026-12-01")
    assert dataclasses.replace(s, date=d1.date, countdown=d1.countdown) == d1
```

- [ ] **Step 2: Run** the tests, expecting FAIL.
- [ ] **Step 3: Implement** `ramp`, `MILESTONES`, `PRESENT_DAYS`, `N_LIGHTS`, `DayState` and `day_state`. `countdown` can call the existing `countdown_text` for now. Task 3 replaces it. Out of season (not Dec 1-25) means `day = 1`.
- [ ] **Step 4: Run** all tests, expecting PASS, including the Task 1 seam test.
- [ ] **Step 5: Commit** `feat(christmas): derive daily scene state from the date`

### Task 3: Captions

**Files:** Modify `scripts/stream-christmas.py`. Test: `scripts/tests/test_christmas.py`.

**Interfaces:**
- Consumes: `DayState.title`, `.countdown`, `.caption_mode`.
- Produces: `countdown_text(today: datetime.date) -> str` (new wording), `check_fits(text: str) -> None`, which raises `ValueError` if `text_width(text) > S`, and `caption_colors(scene, n) -> tuple[title_rgb, count_rgb]`.

Countdown by `days = (next Dec 25 - today).days`:

| days | text |
|---|---|
| 0 | `IT'S TODAY!` |
| 1 | `SANTA TONIGHT!` |
| 2 | `ONLY 2 DAYS!!` |
| 3-7 | `ONLY {days} DAYS!` |
| 8-14 | `{days} DAYS LEFT!` |
| else | `{days} DAYS TO GO` |

Colors: "steady" = (red, green), as `--static-text` does today. "flash" = today's alternation with `flip = 16 if loop == 128 else 8`. "fast" = the same with `flip` halved. "gold" = both `CAPTION_GOLD` steady (the countdown uses `ON_SNOW[CAPTION_GOLD]`). `--static-text` forces "steady", except on day 25, where it stays gold. Both flip values divide every loop and give an even number of flips per loop, so the seam holds.

- [ ] **Step 1: Write the failing tests**

```python
@pytest.mark.parametrize("date,text", [
    ("2026-12-01", "24 DAYS TO GO"), ("2026-12-11", "14 DAYS LEFT!"), ("2026-12-17", "8 DAYS LEFT!"),
    ("2026-12-18", "ONLY 7 DAYS!"), ("2026-12-22", "ONLY 3 DAYS!"), ("2026-12-23", "ONLY 2 DAYS!!"),
    ("2026-12-24", "SANTA TONIGHT!"), ("2026-12-25", "IT'S TODAY!")])
def test_countdown_wording(xmas, date, text):
    assert xmas.countdown_text(datetime.date.fromisoformat(date)) == text

@pytest.mark.parametrize("date,text", [("2026-12-26", "364 DAYS TO GO"), ("2027-01-01", "358 DAYS TO GO")])
def test_countdown_out_of_season(xmas, date, text):
    assert xmas.countdown_text(datetime.date.fromisoformat(date)) == text

def test_every_caption_fits_and_has_glyphs(xmas):
    start = datetime.date(2026, 1, 1)
    for k in range(366):
        s = xmas.day_state(start + datetime.timedelta(k))
        for t in (s.title, s.countdown):
            xmas.check_fits(t)
            assert all(ch in xmas.FONT for ch in t.upper())

def test_check_fits_rejects_long(xmas):
    with pytest.raises(ValueError):
        xmas.check_fits("ONLY 10 DAYS LEFT!")

def test_captions_steady_early_and_with_static_text(xmas):
    for date, opts in [("2026-12-05", xmas.Opts()), ("2026-12-20", xmas.Opts(static_text=True))]:
        sc = xmas.build_scene(xmas.day_state(datetime.date.fromisoformat(date)), opts)
        assert len({xmas.caption_colors(sc, n) for n in range(sc.opts.loop)}) == 1

def test_christmas_captions_steady_gold(xmas):
    sc = xmas.build_scene(xmas.day_state(datetime.date(2026, 12, 25)), xmas.Opts())
    assert {xmas.caption_colors(sc, n) for n in range(64)} == {(xmas.CAPTION_GOLD, xmas.ON_SNOW[xmas.CAPTION_GOLD])}

def test_no_text_draws_no_captions(xmas):
    sc = xmas.build_scene(xmas.day_state(datetime.date(2026, 12, 24)), xmas.Opts(no_text=True))
    f = xmas.render(sc, 0)
    assert all(px not in (xmas.CAPTION_RED, xmas.CAPTION_GREEN) for row in f[:6] for px in row)
```

- [ ] **Step 2: Run** the tests, expecting FAIL.
- [ ] **Step 3: Implement.** Add glyphs `"L": "100100100100111"` and `"F": "111100110100100"`. Every other caption letter already exists. Wire `day_state` to the new `countdown_text`. `draw_captions` uses `caption_colors` and calls `check_fits` on both strings.
- [ ] **Step 4: Run** all tests, expecting PASS.
- [ ] **Step 5: Commit** `feat(christmas): captions get more excited through December`

### Task 4: Snow (count, size, wind) and ground depth

**Files:** Modify `scripts/stream-christmas.py`. Test: `scripts/tests/test_christmas.py`.

**Interfaces:**
- Consumes: `flake_count`, `big_share`, `sway`, `wind_share`, `ground_rise`, `Opts.flakes`.
- Produces: `Scene.flakes: list[Flake]`, where `Flake(x0, y0, v, phase, shape, wind)` has `shape` in `"dot" | "square" | "plus"` and `wind` in `0 | 1` (screen widths per loop). `Scene.ground_top` is the surface row per column after the rise.

Rules:
- Count is `opts.flakes` if it's not `None`, otherwise `state.flake_count`.
- Shapes: `round(count * big_share)` flakes are big, alternating square and plus. Big flakes fall at 1 lap per loop. Dots keep today's 1-or-2 laps (1 only at loop 32).
- `x = round(x0 + wind * S * n / loop + wave(n, 2, loop, phase) * sway) % S`. The wind flakes are the first `round(count * wind_share)`.
- Ground is today's curve minus `ground_rise`, still clamped so rows `TEXT_ROW..63` stay plain snow when captions are on. The trunk is still drawn rows 51-57, and the snow is drawn over it.
- A flake pixel is drawn only where `top_clear <= y < ground_top[x]` (per pixel of a big flake), and never over a dog (Task 5).

- [ ] **Step 1: Write the failing tests**

```python
def scene(xmas, date, **kw):
    return xmas.build_scene(xmas.day_state(datetime.date.fromisoformat(date)), xmas.Opts(**kw))

def test_flake_mix_by_day(xmas):
    early, late = scene(xmas, "2026-12-01"), scene(xmas, "2026-12-24")
    assert len(early.flakes) == 8 and {f.shape for f in early.flakes} == {"dot"} and all(f.wind == 0 for f in early.flakes)
    assert len(late.flakes) == 60 and {"square", "plus"} <= {f.shape for f in late.flakes}
    assert all(f.wind == 1 for f in late.flakes)

def test_flakes_override(xmas):
    assert len(scene(xmas, "2026-12-24", flakes=0).flakes) == 0
    assert len(scene(xmas, "2026-12-01", flakes=40).flakes) == 40

def test_ground_rises(xmas):
    a, b = scene(xmas, "2026-12-01"), scene(xmas, "2026-12-24")
    assert b.ground_top == [g - 5 for g in a.ground_top]
    assert min(b.ground_top) >= 50

def test_countdown_rows_plain_snow(xmas):
    f = xmas.render(scene(xmas, "2026-12-24"), 0)
    assert all(px in (xmas.SNOW,) + tuple(xmas.ON_SNOW.values()) for row in f[xmas.TEXT_ROW - 1:] for px in row)
```

Draw the trunk before the ground in the base layer, so the rising snow buries it and rows `TEXT_ROW - 1..63` stay plain snow.

- [ ] **Step 2: Run** the tests, expecting FAIL.
- [ ] **Step 3: Implement** the rules above.
- [ ] **Step 4: Run** all tests, expecting PASS, seam test included. Eyeball the 24th: `python3 scripts/stream-christmas.py --png-dir /tmp/claude-1000/s/593111895140/scratchpad/d24 --frames 4 --date 2026-12-24`.
- [ ] **Step 5: Commit** `feat(christmas): snow and drifts build through December`

### Task 5: Tree lights, star and huskies

**Files:** Modify `scripts/stream-christmas.py`. Test: `scripts/tests/test_christmas.py`.

**Interfaces:**
- Consumes: `lights_on`, `twinkle`, `star`, `dogs`, `santa`, and `santa_x(scene, n)` from Task 7 (until then, dogs face the tree).
- Produces: `LIGHT_ORDER: list[int]` (fixed shuffle of light indices, seed 25), `Scene.dogs: list[Dog]`, and `Dog(name, x, eye, facing)`. Sprites are `HUSKY_BIG_SIT`, `HUSKY_BIG_SLEEP`, `HUSKY_SMALL_SIT` and `HUSKY_SMALL_SLEEP`, ASCII grids using `#` black `(20, 20, 28)`, `.` white `(235, 240, 255)` (pick a slightly grey white `(210, 215, 230)` if they vanish into snow), `e` eye and space for transparent. There's one optional `t` row variant per sit sprite for the wag.

Lights:
- Lit lights are `LIGHT_ORDER[:lights_on]`. A lit light is off on frame n when `wave(n, rate, loop, phase) < -1 + 0.8 * twinkle`, so `twinkle == 0` means always on.
- Rates come from `(1, 2)` while `twinkle < 0.5` and from `(2, 3, 4)` after. Day 25 uses rate 1.
- Star: "dim" is a steady `(150, 110, 20)` plus shape. "pulse" is today's pulse. "glow" is a steady `(255, 200, 60)` with no outer rays.

Huskies:
- **Big:** about 10x8 sitting, yellow eye `(255, 210, 40)`, at the left (x 2-11), facing right.
- **Small:** about 8x7 sitting, brown eye `(170, 100, 40)`, at the right (x 53-61), facing left.
- Sleep sprites are about 10x5 and 8x4 curled.
- Each dog's bottom row sits on `min(ground_top[x] for x in its span) - 1`.
- **Animation:** "sleep" is one back pixel row rising by 1, 2 cycles per loop. "sit" wags the tail 4 cycles per loop. "alert" uses ears-up rows and 8 cycles per loop. "bounce" is a y offset of `-round(2 * abs(wave(n, 4, loop)))` plus fast wag, and on the 24th each dog's `facing` points toward `santa_x`.
- Dogs are drawn after snow, so flakes never cover them.

- [ ] **Step 1: Write the failing tests**

```python
def test_lights_by_day(xmas):
    assert scene(xmas, "2026-12-01").state.lights_on == 0
    a, b = scene(xmas, "2026-12-10"), scene(xmas, "2026-12-11")
    assert set(xmas.LIGHT_ORDER[:a.state.lights_on]) <= set(xmas.LIGHT_ORDER[:b.state.lights_on])

def test_early_lights_steady(xmas):
    sc = scene(xmas, "2026-12-04", flakes=0)
    frames = [xmas.render(sc, n) for n in range(sc.opts.loop)]
    for i in xmas.LIGHT_ORDER[:sc.state.lights_on]:
        x, y = sc.lights[i]
        assert len({f[y][x] for f in frames}) == 1

def test_dog_eyes(xmas):
    f = xmas.render(scene(xmas, "2026-12-12"), 0)
    flat = [px for row in f for px in row]
    assert flat.count(xmas.EYE_YELLOW) >= 1 and flat.count(xmas.EYE_BROWN) >= 1

def test_dogs_drawn_over_snow(xmas):
    sc = scene(xmas, "2026-12-12", flakes=200)
    for n in range(0, 64, 7):
        f = xmas.render(sc, n)
        for d in sc.dogs:
            assert f[d.eye[1]][d.eye[0]] in (xmas.EYE_YELLOW, xmas.EYE_BROWN)
```

`Dog(name, x, width, eye, facing)`: `eye` is the eye's `(x, y)` pixel in the sitting pose, which doesn't move on "sit" days. `EYE_YELLOW = (255, 210, 40)`, `EYE_BROWN = (170, 100, 40)`.

- [ ] **Step 2: Run** the tests, expecting FAIL.
- [ ] **Step 3: Implement** the lights, star and huskies. Draw the sprites by eye at 6x scale with `--png-dir` until both read as huskies (pointy ears, mask, curled tail, the size difference visible).
- [ ] **Step 4: Run** all tests, expecting PASS, seam test included.
- [ ] **Step 5: Commit** `feat(christmas): tree lights up and two huskies wake up through December`

### Task 6: Presents

**Files:** Modify `scripts/stream-christmas.py`. Test: `scripts/tests/test_christmas.py`.

**Interfaces:**
- Consumes: `presents`, `ground_top`, `Scene.dogs`.
- Produces: `PRESENTS: list[tuple[x0, w, h, body_rgb, ribbon_rgb, on]]` in appearance order, where `on` is `None` (on the snow) or the index of the present it stacks on. `Scene.present_boxes: list[tuple[x0, y0, x1, y1]]`.

Order and placement, all within x 14-51 so they stay clear of the dogs:
`(19, 7, 5, red, gold, None)`, `(40, 6, 4, blue, white, None)`, `(26, 5, 4, green, red, None)`, `(46, 5, 6, purple, gold, None)`, `(20, 5, 3, gold, red, 0)`, `(35, 5, 5, white, red, None)`, `(41, 4, 3, red, white, 1)`, `(15, 4, 4, blue, gold, None)`. Reuse today's three colors. Green is `(30, 150, 60)`, white is `(230, 230, 240)`, and red/gold/blue/purple are today's.

A present with `on is None` sits with its bottom row on `min(ground_top[x0:x0+w]) - 1`. A stacked one sits on its base's top row. Ribbons work as today. Presents go into the base layer, after the tree.

- [ ] **Step 1: Write the failing tests**

```python
def test_present_count(xmas):
    for date, k in [("2026-12-04", 0), ("2026-12-05", 1), ("2026-12-12", 4), ("2026-12-24", 8), ("2026-12-25", 8)]:
        assert len(scene(xmas, date).present_boxes) == k

def test_presents_stay_put(xmas):
    a, b = scene(xmas, "2026-12-09"), scene(xmas, "2026-12-10")  # same ground_rise (2), one new present
    assert len(b.present_boxes) == len(a.present_boxes) + 1
    assert b.present_boxes[:len(a.present_boxes)] == a.present_boxes

def test_presents_clear_of_dogs(xmas):
    sc = scene(xmas, "2026-12-24")
    for (x0, _, x1, _) in sc.present_boxes:
        for d in sc.dogs:
            assert x1 < d.x or x0 > d.x + d.width
```


- [ ] **Step 2: Run** the tests, expecting FAIL.
- [ ] **Step 3: Implement.** `Dog.width` comes from the sprite width.
- [ ] **Step 4: Run** all tests, expecting PASS.
- [ ] **Step 5: Commit** `feat(christmas): presents pile up under the tree`

### Task 7: Santa on the 24th

**Files:** Modify `scripts/stream-christmas.py`. Test: `scripts/tests/test_christmas.py`.

**Interfaces:**
- Consumes: `state.santa`.
- Produces: `SANTA` (ASCII sprite about 20x6: sleigh, Santa, 2-3 reindeer, nose marked `n`) and `santa_x(scene, n) -> int`. Task 5's bounce facing uses it.

Path: left to right, `x = -SANTA_W + round((S + SANTA_W) * n / loop)`, so it's offscreen at both n = 0 and n = loop and the seam holds. `y = 8 + round(wave(n, 1, loop))`, which stays within rows 7-15. It's drawn after the tree, flakes and dogs, and before the captions. Rows `< 7` are never drawn. Rudolph's nose alternates `(255, 30, 30)` / `(120, 20, 20)` at 8 cycles per loop.

- [ ] **Step 1: Write the failing tests**

```python
def test_santa_only_on_24th(xmas):
    for date, want in [("2026-12-23", False), ("2026-12-24", True), ("2026-12-25", False)]:
        sc = scene(xmas, date)
        seen = any(xmas.SANTA_RED in row for n in range(64) for row in xmas.render(sc, n))
        assert seen == want

def test_santa_below_title(xmas):
    sc = scene(xmas, "2026-12-24")
    for n in range(64):
        f = xmas.render(sc, n)
        assert all(xmas.SANTA_RED not in f[y] for y in range(7))

def test_santa_crosses_screen(xmas):
    sc = scene(xmas, "2026-12-24")
    assert xmas.santa_x(sc, 0) <= -xmas.SANTA_W and xmas.santa_x(sc, 32) in range(0, 64)
```

`SANTA_RED` is Santa's suit color. Make it distinct from `CAPTION_RED`, the light reds and the present red, for example `(200, 20, 30)`, so these tests can identify it.

- [ ] **Step 2: Run** the tests, expecting FAIL.
- [ ] **Step 3: Implement**, then wire `santa_x` into the Task 5 dog facing.
- [ ] **Step 4: Run** all tests, expecting PASS, seam test included.
- [ ] **Step 5: Commit** `feat(christmas): Santa flies over on Christmas Eve`

### Task 8: `--month-sheet`, GIF size report, docs

**Files:** Modify `scripts/stream-christmas.py` (argparse, `main`, module docstring) and `README.md` (the Scripts section, if it documents flags). Test: `scripts/tests/test_christmas.py`.

**Interfaces:**
- Produces: `month_sheet(opts: Opts, year: int, path: str) -> None`, which writes a 5x5 grid of days 1-25 of December `year`. `year` is that of `--date` or today. Each tile is frame `loop // 2` at 3x scale, with a 10 px label strip below drawn in the 3x5 font at 2x: `DEC N`. The background is `SKY`.

- [ ] **Step 1: Write the failing test**

```python
def test_month_sheet(xmas, tmp_path):
    out = tmp_path / "sheet.png"
    xmas.main(["--month-sheet", str(out), "--date", "2026-12-14"])
    from PIL import Image
    im = Image.open(out)
    assert im.size == (5 * 64 * 3, 5 * (64 * 3 + 10))
```

- [ ] **Step 2: Run** it, expecting FAIL.
- [ ] **Step 3: Implement** `month_sheet` and the flag. `main` returns normally after writing the sheet (no `sys.exit`), so the test can call it. After `--gif` saves, print `wrote OUT: N frames at F fps, K KB` to stderr. Update the module docstring: describe the daily progression, `--month-sheet`, and that `--flakes` now overrides the daily count.
- [ ] **Step 4: Run** all tests, expecting PASS.
- [ ] **Step 5: Verify by eye and by size**

```bash
python3 scripts/stream-christmas.py --month-sheet /tmp/claude-1000/s/593111895140/scratchpad/sheet.png --date 2026-12-14
for d in 01 12 24 25; do python3 scripts/stream-christmas.py --gif /tmp/claude-1000/s/593111895140/scratchpad/d$d.gif --date 2026-12-$d; done
```

Expected: the sheet shows a clear calm-to-busy arc with a calm 25th. `d24.gif` is about 150 KB or less. If it's bigger, lower the day-24 `flake_count` (the `52` in Task 2's formula) until it fits, and rerun the tests.
- [ ] **Step 6: Commit** `feat(christmas): add --month-sheet preview and GIF size report`
