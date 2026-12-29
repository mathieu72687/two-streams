"""The benchmark on a tiny video: does it run, and does it measure the right jobs?"""
import json
import shutil
from pathlib import Path

import pytest

import bench

SAVED = Path(__file__).parents[1] / "bench/results.json"


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg is not installed")
def test_small_run():
    r = bench.measure(seconds=3, short=1, runs=1, main=(640, 360, 10, "400k"), sub=(160, 90, 5, "50k"))
    assert set(r["jobs"]) == {"look_main", "look_sub", "record_main"}
    assert r["seconds"] == 2


def test_recording_never_decodes():
    c = bench.record("in.mp4", 5, "out.mp4")
    assert c[c.index("-c") + 1] == "copy" and "-vf" not in c


def test_both_looks_give_the_detector_the_same_picture():
    a, b = bench.look("main.mp4", 5), bench.look("sub.mp4", 5)
    assert [x for x in a if x != "main.mp4"] == [x for x in b if x != "sub.mp4"]


def test_saved_results_can_be_shown():
    text = bench.show(json.loads(SAVED.read_text()))
    assert "two streams" in text and "predicts 40 times" in text
