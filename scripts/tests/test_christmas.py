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
