"""Masks, zones and areas: old and new ways of writing them."""
import pytest

from test_check import BOTH, MAIN, SUB, inputs, kinds, one

SPLIT = inputs((MAIN, ["record"]), (SUB, ["detect"]))
HD = {"detect": {"width": 1280, "height": 720}}
CORNER = "0,0,640,0,640,360,0,360"   # the top left quarter of 1280x720
QUARTER = "0,0,0.5,0,0.5,0.5,0,0.5"


@pytest.mark.parametrize("written, expected", [
    (CORNER, QUARTER),
    ([CORNER], QUARTER),
    ([CORNER, QUARTER], [QUARTER, QUARTER]),
    ({"tree": {"coordinates": CORNER, "enabled": False}}, {"tree": {"coordinates": QUARTER}}),
    ({"tree": {"coordinates": [CORNER]}}, {"tree": {"coordinates": QUARTER}}),
])
def test_every_way_to_write_a_motion_mask(written, expected):
    r = one({**SPLIT, **HD, "motion": {"mask": written}})
    assert kinds(r) == ["pixels"]
    assert r.change == {"motion": {"mask": expected}}


def test_zone_as_a_list_of_points():
    r = one({**SPLIT, **HD, "zones": {"door": {"coordinates": ["0,0", "640,0", "640,360", "0,360"]}}})
    assert r.change == {"zones": {"door": {"coordinates": QUARTER}}}


def test_object_masks_and_a_global_mask():
    r = one({**SPLIT, **HD, "objects": {"mask": CORNER, "filters": {"cat": {"mask": CORNER}, "dog": None}}},
            motion={"mask": CORNER})
    assert kinds(r) == ["pixels"] * 3
    assert r.change["objects"] == {"mask": QUARTER, "filters": {"cat": {"mask": QUARTER}}}
    assert r.change["motion"] == {"mask": QUARTER}


@pytest.mark.parametrize("mask", [QUARTER, "0,0,1,0,1,1,0,1", "", None, []])
def test_fractions_and_empty_masks_are_left_alone(mask):
    r = one({**SPLIT, **HD, "motion": {"mask": mask}})
    assert r.findings == [] and r.change == {}


@pytest.mark.parametrize("mask", ["0,0,640", "a,b,c,d,e,f", "0,0,640,0,640,360,0"])
def test_unreadable_mask(mask):
    assert kinds(one({**SPLIT, **HD, "motion": {"mask": mask}})) == ["config"]


def test_mask_drawn_for_a_larger_picture_is_not_converted():
    r = one({**SPLIT, "detect": {"width": 640, "height": 360}, "motion": {"mask": "0,0,1280,0,1280,720,0,720"}})
    assert "drawn for another size" in r.findings[0][1] and r.change == {}


def test_the_last_pixel_is_exactly_one():
    r = one({**SPLIT, **HD, "motion": {"mask": "0,0,1280,0,1280,720,0,720"}})
    assert r.change["motion"]["mask"] == "0,0,1,0,1,1,0,1"


def test_unknown_detect_size_is_reported_but_not_converted():
    r = one({**SPLIT, "motion": {"mask": CORNER}})
    assert kinds(r) == ["pixels"] and r.change == {} and "to convert" in r.notes[-1]


def test_mask_is_converted_with_the_old_size_not_the_new_one():
    r = one({**inputs((MAIN, ["detect", "record"])), **HD, "motion": {"mask": CORNER}}, BOTH)
    assert r.change["detect"] == {"width": 640, "height": 360}
    assert r.change["motion"]["mask"] == QUARTER


def test_without_a_detect_size_the_stream_size_is_used():
    r = one({**inputs((MAIN, ["detect", "record"])), "motion": {"mask": "0,0,1280,0,1280,720,0,720"}}, BOTH)
    assert r.change["motion"]["mask"] == QUARTER


def test_areas_in_pixels():
    areas = {"person": {"min_area": 9216, "max_area": 24000000}, "cat": {"min_area": 0.01, "max_area": 0.5}}
    r = one({**SPLIT, **HD, "objects": {"filters": areas}})
    assert r.change == {"objects": {"filters": {"person": {"min_area": 0.01}}}}
