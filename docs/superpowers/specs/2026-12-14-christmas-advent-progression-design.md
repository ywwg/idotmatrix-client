# Christmas scene: advent progression

## Intent

`scripts/stream-christmas.py` renders a 64x64 Christmas scene for an iDotMatrix display. The owner regenerates it each morning with `--gif` and uploads it with `idm gif upload`. It's a home decoration for two people and their two huskies.

Today the scene looks the same every day. The goal is an advent-calendar feel. Dec 1 is calm and sparse. Each day adds a little, and by the 24th there's a full snowstorm, a lit tree, a pile of presents and excited dogs, with Santa flying across the sky as the finale. Charm beats realism.

## Goals

- Every element of the scene is driven by the date (`--date` overrides it).
- The ramp is smooth day to day. Things that accumulate (lights, presents) are monotonic: whatever was there yesterday is still there today, in the same place.
- Two black-and-white huskies join the scene and follow the same calm-to-excited arc.
- Santa appears only on the 24th.
- The bottom caption gets more excited as the month goes on.
- A `--month-sheet OUT.png` option previews Dec 1-25 in one image.

## Non-goals

- Optimizing stream mode. Streaming doesn't look good on the device and isn't how the scene gets used. Stream mode must keep working (same date logic, no crash), but its pixel cost is not a constraint.
- Changes to the Rust CLI, the Tauri app, or the mobile app.
- Splitting the script into a package.

## Anti-goals

- A GIF that visibly jumps at the loop point. Every animated element must complete a whole number of cycles or screen-laps per `LOOP`.
- Early December looking busy. Days 1-7 should read as quiet: few small flakes, no lights, no presents, steady captions, sleeping dogs.
- Captions clipped off the edge of the screen.
- Huskies that don't read as huskies (pointy ears, mask, curled tail) or that are hidden behind presents.

## Constraints

- 64x64 pixels. 3x5 font, 4 px per character, so 16 characters max per line.
- Single file, standard library only, plus Pillow for `--gif` / `--png-dir` / `--month-sheet`.
- The existing seamless-loop rules: vertical fall is a whole number of screen heights per loop, sideways motion is either a sine with whole cycles per loop or a whole number of screen widths per loop, and caption color flips divide `LOOP`.
- `--loop 32/64/128` all still work.
- GIF size matters a bit: upload costs about 1 second per 4 KB chunk. Today's GIF is about 50 KB. Print the GIF size on generation. Day 24 should stay reasonable for a daily upload (target under ~150 KB at the default loop). Reduce flake count before you cut features.

## Approaches considered

1. **One script, an intensity dial plus milestone days.** Chosen. `day` comes from the date, `intensity = (day - 1) / 23` clamped to 0..1. Continuous features read intensity. Discrete events read a small, editable milestone table. Sprites are ASCII grids in the file, like the existing font.
2. **Split into a package** (`snow.py`, `dogs.py`, ...). Rejected as overkill for a personal decoration, and it loses "just run the script".
3. **A hand-tuned 24-day table** with every knob for every day. Rejected because it's tedious to edit and easy to make jumpy.

## Design (decided with the owner)

### Day mapping

- Dec 1-24: `day` = day of month, intensity ramps from 0 to 1.
- Dec 25: **calmer than the lead-up**, the quiet morning after. Santa is gone ("job done"). Accumulated things stay at their full day-24 state: snow depth, all presents, all lights. The motion settles down:
  - Snow: a gentle, pleasant fall. A moderate number of flakes, a few big ones, a soft sway and no wind.
  - Lights: all on, with a slow, gentle twinkle. The star glows without the hard pulse.
  - Huskies: asleep again, curled up in the snow.
  - Captions: "MERRY CHRISTMAS!" and "IT'S TODAY!" in steady gold, no flashing. (Steady gold is the builder's call.)
- Any other date (November, Dec 26 onwards): looks like Dec 1.
- `--date` keeps working for previews.

### Snow

- Flake count ramps from about 8 on day 1 to about 60 on day 24. `--flakes N` becomes an optional override of the computed count.
- Size: day 1 is all 1-pixel flakes. Bigger flakes (2x2 and 5-pixel plus shapes) start mixing in mid-month (around day 10), and their share grows toward the 24th.
- Wind: day 1 falls almost straight down with the existing small sway. From around day 8 the sway grows. By the late days the snow blows hard on a diagonal, with horizontal travel of a whole number of screen widths per loop. The step from "big sway" to "true sideways travel" should look gradual. That might mean blowing only some flakes at first, or a mix.

### Ground

- The snowbank deepens from roughly today's level on day 1 to about 5 rows deeper on day 24, keeping its gentle unevenness. (Builder's call after review: 6 rows would bury the whole trunk, rows 51-57, and touch the bottom tier. 5 leaves a sliver of trunk showing. Confirm on the month sheet.)
- The trunk's base gets buried as the snow rises. Presents and huskies sit on the snow surface and ride up with it.
- The countdown caption still sits on clean snow at the bottom.

### Tree, lights, star

- Day 1: a bare green tree. The star is unlit or a dim, steady glow.
- Lights come on a few per day, starting around day 3, in a fixed shuffled order so they spread over the tree. All lights are on by the 24th. Lit lights never go out on a later day.
- Blinking: the early lights are steady, and twinkle frequency and amount increase with intensity.
- The star starts pulsing in the back half of the month (around day 12).

### Presents

- The first present appears around day 5, then about one every 2-3 days, up to about 8 by the 24th.
- They're placed around the trunk base. Some stack. Each present keeps its position and look once it has appeared.
- They sit in front of the tree's bottom tier where they overlap it. They must not cover the huskies.

### Huskies

- Two black-and-white huskies, one on each side of the tree, clear of the presents.
- **The bigger one** is about 10x8 pixels, with **yellow eyes**. **The smaller one** is about 8x7, with **brown eyes**.
- Look: black back, ears and tail, white face mask, muzzle and belly, pointy upright ears, tail curled over the back. Eyes are one pixel each, set in the white mask. The brown eye is a warm brown pushed slightly toward amber so it reads against the black and white.
- Behavior by phase:
  - About days 1-7: asleep, curled up in the snow, maybe with a slow breathing movement.
  - About days 8-17: sitting up with slow tail wags.
  - About days 18-23: ears up, faster wags.
  - Day 24: bouncing, with their heads turning to follow Santa.
  - Day 25: asleep again (see Day mapping).
- All dog animation completes whole cycles per loop.

### Santa (24th only)

- A sleigh with Santa and 2-3 reindeer, about 20x6 pixels, crossing the sky once per loop. Rudolph's nose blinks red.
- Flies in the sky band above the tree's shoulders, under the title caption.

### Captions

- Top: "MERRY CHRISTMAS" with **no "!"** early, steady color. Red/green flashing starts mid-month (around day 11) and gets faster toward the 24th, within the loop-divisibility rule. The "!" comes back for the last week ("MERRY CHRISTMAS!").
- The bottom caption follows the same steady-then-flashing ramp as the title, half a flip period out of phase like today. `--static-text` keeps both solid. (Builder's call after review.)
- Bottom, by days left (`25 - day`):

  | Days left | Text |
  |---|---|
  | 24-15 | `N DAYS TO GO` |
  | 14-8 | `N DAYS LEFT!` |
  | 7-3 | `ONLY N DAYS!` |
  | 2 | `ONLY 2 DAYS!!` |
  | 1 | `SANTA TONIGHT!` |
  | 0 | `IT'S TODAY!` |

  Before Dec 1 and after Dec 25, keep the existing countdown wording to next Christmas (`N DAYS TO GO`). If it runs over 16 characters (e.g. "330 DAYS TO GO" is 14 and fits), fall back to something shorter.
- Add the missing glyphs `L` and `F` (and any others a new caption needs) to the 3x5 font.
- Add a check that raises an error at generation time if any caption is wider than 64 pixels.

### `--month-sheet OUT.png`

- Renders one frame from each of days 1-25 in a labeled 5x5 grid (scaled up) and exits.
- Pick a frame where Santa is visible on the 24th.

## Left to the builder

- Exact milestone days and ramp curves within the "around day N" guidance. Keep them in one easy-to-edit table near the top of the file.
- Exact pixel art for the huskies, presents and Santa, within the sizes and looks above.
- Present colors and ribbons. Reuse the existing palette.
- The breathing and bouncing details, and the Santa flight path and direction.
- Whether the brown/yellow-eyed dog goes on the left or right.
- How the wind transitions from sway to true sideways travel.
- How to keep the day-24 GIF size reasonable.
