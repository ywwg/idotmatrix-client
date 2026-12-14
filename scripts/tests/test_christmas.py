import dataclasses
import datetime

import pytest


def scene(xmas, date, **kw):
    return xmas.build_scene(xmas.day_state(datetime.date.fromisoformat(date)), xmas.Opts(**kw))


@pytest.mark.parametrize("loop", [32, 64, 128])
@pytest.mark.parametrize("date", ["2026-11-15", "2026-12-01", "2026-12-08", "2026-12-12",
                                  "2026-12-18", "2026-12-24", "2026-12-25"])
def test_loop_is_seamless(xmas, loop, date):
    sc = scene(xmas, date, loop=loop)
    assert xmas.render(sc, loop) == xmas.render(sc, 0)


def test_import_has_no_side_effects(xmas, capsys):
    assert capsys.readouterr().out == ""


def D(xmas, s):
    return xmas.day_state(datetime.date.fromisoformat(s))


def test_day1_is_calm(xmas):
    s = D(xmas, "2026-12-01")
    assert (s.flake_count, s.big_share, s.wind_share, s.lights_on, s.presents, s.dogs, s.santa) == (8, 0, 0, 0, 0, "sleep", False)
    assert s.caption_mode == "steady" and s.title == "MERRY CHRISTMAS"


def test_day24_is_peak(xmas):
    s = D(xmas, "2026-12-24")
    assert (s.flake_count, s.ground_rise, s.lights_on, s.presents, s.dogs, s.santa) == (60, 5, xmas.N_LIGHTS, 8, "bounce", True)


def test_day25_is_calm_but_full(xmas):
    s = D(xmas, "2026-12-25")
    assert (s.ground_rise, s.lights_on, s.presents, s.dogs, s.santa, s.wind_share, s.caption_mode) == (5, xmas.N_LIGHTS, 8, "sleep", False, 0, "gold")


def test_accumulation_is_monotonic(xmas):
    days = [D(xmas, f"2026-12-{d:02d}") for d in range(1, 26)]
    for a, b in zip(days, days[1:]):
        assert b.lights_on >= a.lights_on and b.presents >= a.presents and b.ground_rise >= a.ground_rise


@pytest.mark.parametrize("date", ["2026-11-30", "2026-12-26", "2026-12-31", "2027-01-01"])
def test_out_of_season_is_calm(xmas, date):
    s, d1 = D(xmas, date), D(xmas, "2026-12-01")
    assert dataclasses.replace(s, date=d1.date, countdown=d1.countdown) == d1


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
            assert all(ch in xmas.FONT for ch in t.upper()), t


def test_check_fits_rejects_long(xmas):
    with pytest.raises(ValueError):
        xmas.check_fits("ONLY 10 DAYS LEFT!")


def test_captions_steady_early_and_with_static_text(xmas):
    for date, kw in [("2026-12-05", {}), ("2026-12-20", {"static_text": True})]:
        sc = scene(xmas, date, **kw)
        assert len({xmas.caption_colors(sc, n) for n in range(sc.opts.loop)}) == 1


def test_captions_flash_mid_month(xmas):
    sc = scene(xmas, "2026-12-14")
    assert len({xmas.caption_colors(sc, n) for n in range(sc.opts.loop)}) > 1


def test_christmas_captions_steady_gold(xmas):
    sc = scene(xmas, "2026-12-25")
    assert {xmas.caption_colors(sc, n) for n in range(64)} == {(xmas.CAPTION_GOLD, xmas.ON_SNOW[xmas.CAPTION_GOLD])}


def test_no_text_draws_no_captions(xmas):
    f = xmas.render(scene(xmas, "2026-12-24", no_text=True), 0)
    assert all(px not in (xmas.CAPTION_RED, xmas.CAPTION_GREEN) for row in f[:6] for px in row)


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


def test_lights_by_day(xmas):
    assert scene(xmas, "2026-12-01").state.lights_on == 0
    a, b = scene(xmas, "2026-12-10"), scene(xmas, "2026-12-11")
    assert set(xmas.LIGHT_ORDER[:a.state.lights_on]) <= set(xmas.LIGHT_ORDER[:b.state.lights_on])


def test_day1_tree_is_bare(xmas):
    sc = scene(xmas, "2026-12-01", flakes=0)
    for n in range(sc.opts.loop):
        f = xmas.render(sc, n)
        assert all(f[y][x] not in xmas.LIGHT_COLORS for x, y in sc.lights)


def test_early_lights_steady(xmas):
    sc = scene(xmas, "2026-12-04", flakes=0)
    assert sc.state.lights_on > 0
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
            assert x1 < d.x or x0 > d.x + d.width - 1


def test_santa_only_on_24th(xmas):
    for date, want in [("2026-12-23", False), ("2026-12-24", True), ("2026-12-25", False)]:
        sc = scene(xmas, date)
        seen = any(xmas.SANTA_RED in row for n in range(64) for row in xmas.render(sc, n))
        assert seen == want, date


def test_santa_below_title(xmas):
    sc = scene(xmas, "2026-12-24")
    for n in range(64):
        f = xmas.render(sc, n)
        assert all(xmas.SANTA_RED not in f[y] for y in range(7))


def test_santa_crosses_screen(xmas):
    sc = scene(xmas, "2026-12-24")
    assert xmas.santa_x(sc, 0) <= -xmas.SANTA_W and xmas.santa_x(sc, 32) in range(0, 64)


def test_dogs_watch_santa(xmas):
    sc = scene(xmas, "2026-12-24")
    big = next(d for d in sc.dogs if d.name == "big")
    assert xmas.dog_facing(sc, big, 0) == -1    # Santa still off to the left
    assert xmas.dog_facing(sc, big, 60) == 1    # Santa has flown past to the right


def test_month_sheet(xmas, tmp_path):
    out = tmp_path / "sheet.png"
    xmas.main(["--month-sheet", str(out), "--date", "2026-12-14"])
    from PIL import Image
    im = Image.open(out)
    assert im.size == (5 * 64 * 3, 5 * (64 * 3 + 10))


def test_gif_reports_size(xmas, tmp_path, capsys):
    out = tmp_path / "x.gif"
    xmas.main(["--gif", str(out), "--date", "2026-12-01", "--loop", "32"])
    assert f"{round(out.stat().st_size / 1024)} KB" in capsys.readouterr().err


def test_stream_scene_rolls_over_at_midnight(xmas):
    sc = scene(xmas, "2026-12-23")
    assert xmas.scene_for(sc, datetime.date(2026, 12, 23)) is sc
    nxt = xmas.scene_for(sc, datetime.date(2026, 12, 24))
    assert nxt.state.santa and nxt.opts == sc.opts


def test_santa_keeps_flying_when_streaming(xmas):
    sc = scene(xmas, "2026-12-24")
    assert xmas.render(sc, 64 * 10 + 32) == xmas.render(sc, 32)


def test_lit_lights_keep_their_color(xmas):
    for d in range(1, 25):
        a, b = scene(xmas, f"2026-12-{d:02d}"), scene(xmas, f"2026-12-{d + 1:02d}")
        for i in xmas.LIGHT_ORDER[:a.state.lights_on]:
            assert a.light_color[i] == b.light_color[i], (d, i)


def test_lights_not_drawn_over_presents(xmas):
    sc = scene(xmas, "2026-12-24", flakes=0)
    for n in range(sc.opts.loop):
        f = xmas.render(sc, n)
        for x0, y0, x1, y1 in sc.present_boxes:
            assert all(f[y][x] not in xmas.LIGHT_COLORS for y in range(y0, y1 + 1) for x in range(x0, x1 + 1))


def test_presents_rest_on_snow(xmas):
    for date in ("2026-12-12", "2026-12-24"):
        sc = scene(xmas, date)
        for k, (x0, _, x1, y1) in enumerate(sc.present_boxes):
            if xmas.PRESENTS[k][5] is None:
                assert all(sc.base[y1 + 1][x] != xmas.SKY for x in range(x0, x1 + 1)), (date, k)


@pytest.mark.parametrize("argv,loop,fps", [
    (["--gif", "x.gif"], 128, 16),
    (["--month-sheet", "m.png"], 128, 16),
    ([], 64, 5),
    (["--gif", "x.gif", "--loop", "64"], 64, 8),
    (["--gif", "x.gif", "--loop", "32"], 32, 8),
    (["--gif", "x.gif", "--fps", "10"], 128, 10),
])
def test_default_loop_and_fps(xmas, argv, loop, fps):
    args = xmas.parse_args(argv)
    assert (args.loop, args.fps) == (loop, fps)
