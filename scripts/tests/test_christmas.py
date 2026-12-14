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
