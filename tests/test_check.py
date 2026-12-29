"""What the tool finds, and what it proposes."""
from pathlib import Path

import pytest
import yaml

from twostreams.check import check
from twostreams.config import merge, read, read_streams, video

EXAMPLES = Path(__file__).parents[1] / "examples"
MAIN, SUB = "rtsp://192.0.2.11:554/main", "rtsp://192.0.2.11:554/sub"
BOTH = {"cam_a": {"main": video("2560x1440@25", ""), "sub": video({"size": "640x360@10", "path": SUB}, "")}}


def inputs(*pairs):
    return {"ffmpeg": {"inputs": [{"path": p, "roles": r} for p, r in pairs]}}


def one(camera, streams=None, **rest):
    [r] = check({"cameras": {"cam_a": camera}, **rest}, streams)
    return r


def kinds(r):
    return [k for k, _ in r.findings]


def example():
    return read(EXAMPLES / "frigate.yml"), read_streams(EXAMPLES / "streams.yml")


def test_examples():
    a, b, c = check(*example())
    assert kinds(a) == ["main", "pixels"]
    assert kinds(b) == ["ratio", "main", "pixels"]
    assert c.findings == [] and c.change == {}


def test_the_proposed_change_leaves_nothing_to_find():
    config, streams = example()
    change = {"cameras": {r.name: r.change for r in check(config, streams)}}
    change = yaml.safe_load(yaml.safe_dump(change))
    again = check(merge(config, change), streams)
    assert [r.findings for r in again] == [[], [], []]
    assert [r.before for r in again] == [r.after for r in check(config, streams)]


def test_estimate_is_width_times_height_times_rate():
    r = one(inputs((MAIN, ["detect", "record"])), BOTH)
    assert (r.before, r.after) == (2560 * 1440 * 25, 640 * 360 * 10)


def test_detect_size_and_rate_do_not_reduce_the_estimate():
    small = {**inputs((MAIN, ["detect", "record"])), "detect": {"width": 640, "height": 360, "fps": 1}}
    assert one(small, BOTH).before == 2560 * 1440 * 25


def test_only_stream_without_roles_gets_detect():
    cam = {"ffmpeg": {"inputs": [{"path": MAIN}]}}
    assert kinds(one(cam, BOTH)) == ["main"]


def test_two_inputs_on_the_same_stream():
    r = one(inputs((MAIN, ["record"]), (MAIN, ["detect"])))
    assert kinds(r) == ["main"]


def test_restream_is_followed_back_to_the_camera():
    streams = {"streams": {"cam_a": ["rtsp://viewer:x@192.0.2.11:554/main#backchannel=0"]}}
    r = one(inputs(("rtsp://127.0.0.1:8554/cam_a", ["record"]), (MAIN, ["detect"])), go2rtc=streams)
    assert kinds(r) == ["main"]


def test_restream_of_itself_does_not_hang():
    loop = {"streams": {"cam_a": "rtsp://127.0.0.1:8554/cam_a"}}
    assert kinds(one(inputs(("rtsp://127.0.0.1:8554/cam_a", ["detect", "record"])), go2rtc=loop)) == ["main"]


def test_swapped_streams_are_found_when_the_paths_are_known():
    known = {"cam_a": {"main": video({"size": "2560x1440@25", "path": MAIN}, ""), "sub": BOTH["cam_a"]["sub"]}}
    assert kinds(one(inputs((MAIN, ["detect"]), (SUB, ["record"])), known)) == ["main"]


def test_one_stream_never_recorded_is_not_guessed():
    r = one(inputs((SUB, ["detect"])))
    assert r.findings == [] and "doesn't say" in r.notes[0]


def test_second_stream_as_heavy_as_the_main_is_no_gain():
    known = {"cam_a": {"main": video("640x360@10", ""), "sub": video("640x360@10", "")}}
    assert one(inputs((MAIN, ["detect", "record"])), known).findings == []


def test_audio_stays_and_the_password_is_not_printed():
    cam = inputs(("rtsp://viewer:p@ss/w0rd@192.0.2.11:554/main", ["detect", "record", "audio"]))
    r = one(cam, BOTH)
    first, second = r.change["ffmpeg"]["inputs"]
    assert first == {"path": "rtsp://viewer:***@192.0.2.11:554/main", "roles": ["record", "audio"]}
    assert second == {"path": SUB, "roles": ["detect"]}
    assert any("password" in n for n in r.notes)


def test_restreamed_second_stream_must_be_declared():
    known = {"cam_a": {"main": video("2560x1440@25", ""),
                       "sub": video({"size": "640x360@10", "path": "rtsp://127.0.0.1:8554/cam_a_sub"}, "")}}
    r = one(inputs((MAIN, ["detect", "record"])), known)
    assert r.change["ffmpeg"]["inputs"][1]["input_args"] == "preset-rtsp-restream"
    assert "declare cam_a_sub under go2rtc.streams first" in r.notes


def test_detection_off_still_decodes():
    r = one({**inputs((MAIN, ["detect", "record"])), "detect": {"enabled": False}})
    assert kinds(r) == ["main"] and "still decodes" in r.notes[0]


@pytest.mark.parametrize("width, height, wrong", [(1024, 576, True), (1024, 768, False), (800, 600, False)])
def test_ratio_of_a_4_3_stream(width, height, wrong):
    known = {"cam_a": {"sub": video("800x600@10", "")}}
    cam = {**inputs((MAIN, ["record"]), (SUB, ["detect"])), "detect": {"width": width, "height": height}}
    r = one(cam, known)
    assert kinds(r) == (["ratio"] if wrong else [])
    assert r.change == ({"detect": {"width": 1024, "height": 768}} if wrong else {})


def test_nearly_the_same_ratio_is_accepted():
    known = {"cam_a": {"sub": video("640x352@10", "")}}
    cam = {**inputs((MAIN, ["record"]), (SUB, ["detect"])), "detect": {"width": 640, "height": 360}}
    assert one(cam, known).findings == []


def test_global_detect_size_is_inherited_and_half_a_size_is_reported():
    cam = inputs((MAIN, ["record"]), (SUB, ["detect"]))
    known = {"cam_a": {"sub": video("800x600@10", "")}}
    assert kinds(one(cam, known, detect={"width": 1024, "height": 576})) == ["ratio"]
    assert kinds(one(cam, known, detect={"width": 1280})) == ["config"]


def test_disabled_camera_is_skipped():
    assert check({"cameras": {"cam_a": {"enabled": False, **inputs((MAIN, ["detect", "record"]))}}}) == []


@pytest.mark.parametrize("camera", [{}, {"ffmpeg": None}, {"ffmpeg": {"inputs": None}}, {"ffmpeg": {"inputs": ["x"]}},
                                    inputs((MAIN, ["record"]), (SUB, ["audio"])), {"detect": 5, "zones": []}])
def test_broken_cameras_are_reported_not_crashed_on(camera):
    assert kinds(one(camera)) == ["config"]
