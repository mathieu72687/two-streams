"""Decides what is wrong with one camera, and what to write instead."""
from dataclasses import dataclass, field

from . import pixels
from .config import RESTREAM, merge, redact, section, source

RATIO_TOLERANCE = 0.03  # 640x352 for a 16:9 picture is fine, 4:3 is not


@dataclass
class Report:
    name: str
    findings: list = field(default_factory=list)  # (kind, sentence): main, ratio, pixels, config
    notes: list = field(default_factory=list)
    change: dict = field(default_factory=dict)
    before: float | None = None                   # decoded pixels per second, estimated
    after: float | None = None

    def add(self, kind, sentence):
        self.findings.append((kind, sentence))


def check(config, streams=None):
    """One Report per enabled camera."""
    shared = {k: v for k in ("detect", "ffmpeg", "motion", "objects") if (v := section(config, k))}
    go2rtc = section(config, "go2rtc", "streams")
    return [check_camera(str(name), merge(shared, cam), go2rtc, (streams or {}).get(name, {}))
            for name, cam in section(config, "cameras").items()
            if isinstance(cam, dict) and cam.get("enabled", True)]


def roles(entry):
    r = entry.get("roles") or []
    return [r] if isinstance(r, str) else list(r)


def check_camera(name, cam, go2rtc, known):
    r = Report(name)
    raw = section(cam, "ffmpeg").get("inputs")
    inputs = [i for i in raw if isinstance(i, dict) and i.get("path")] if isinstance(raw, list) else []
    detect = next((i for i in inputs if "detect" in roles(i)), None)
    if detect is None and len(inputs) == 1:
        detect = inputs[0]  # Frigate gives the role to an only stream
    if detect is None:
        r.add("config", "no input has the detect role" if inputs else "no input with a path")
        return r

    main, sub = known.get("main"), known.get("sub")
    on_main = opens_main(detect, inputs, go2rtc, main, sub)
    video = main if on_main else sub if on_main is False else None
    r.before = r.after = video.rate if video else None
    if on_main is None:
        r.notes.append("one stream, not recorded: the config doesn't say if it is the large one")
    if section(cam, "detect").get("enabled") is False and on_main:
        r.notes.append("detection is off here, but Frigate still decodes this stream, for motion")

    w, h = section(cam, "detect").get("width"), section(cam, "detect").get("height")
    size = (w, h) if w and h else (video.width, video.height) if video else None
    new_size = None
    if (w or h) and not (w and h):
        r.add("config", "only one of detect.width and detect.height is set: set both or none")
    elif w and video and off(w / h, video.width / video.height):
        new_size = (w, 2 * round(w * video.height / video.width / 2))
        r.add("ratio", f"detect is {w}x{h} but its stream is {video.width}x{video.height}: "
                       "the detector sees a distorted picture")

    if on_main and not (main and sub and sub.rate >= main.rate):
        r.add("main", "the detector decodes the main stream")
        if not sub:
            r.notes.append("look for a second stream in the camera's settings, then add it to the streams file")
        elif not sub.path:
            r.after = sub.rate
            r.notes.append("add the path of the second stream to the streams file to get the full change")
        else:
            r.after = sub.rate
            new_size = (sub.width, sub.height)
            r.change = {"ffmpeg": {"inputs": split(inputs, detect, sub, go2rtc, r.notes)}}
            if main and off(main.width / main.height, sub.width / sub.height):
                r.notes.append("the two streams have different shapes: compare the pictures before trusting masks")

    fix_pixels(r, cam, size)
    if new_size:
        r.change = merge(r.change, {"detect": {"width": new_size[0], "height": new_size[1]}})
    return r


def off(a, b):
    return abs(a / b - 1) > RATIO_TOLERANCE


def opens_main(detect, inputs, go2rtc, main, sub):
    """True, False, or None when neither file can tell."""
    seen = source(detect["path"], go2rtc)
    for video, answer in ((main, True), (sub, False)):
        if video and video.path and source(video.path, go2rtc) == seen:
            return answer
    record = next((i for i in inputs if "record" in roles(i)), None)
    if record:
        return source(record["path"], go2rtc) == seen
    return True if main else None


def split(inputs, detect, sub, go2rtc, notes):
    """The same inputs, with the detect role moved to the second stream."""
    out = []
    for i in inputs:
        keep = [x for x in roles(i) if x != "detect"]
        if i is not detect:
            out.append({**i, "path": redact(i["path"])})
        elif keep:
            out.append({**i, "path": redact(i["path"]), "roles": keep})
    new = {"path": redact(sub.path), "roles": ["detect"]}
    if "hwaccel_args" in detect:
        new["hwaccel_args"] = detect["hwaccel_args"]
    if m := RESTREAM.match(sub.path):
        new["input_args"] = "preset-rtsp-restream"
        if m[1] not in go2rtc:
            notes.append(f"declare {m[1]} under go2rtc.streams first")
    if any("***" in i["path"] for i in out + [new]):
        notes.append("*** hides a password: keep your own")
    return out + [new]


def fix_pixels(r, cam, size):
    """Finds what is written in pixels; writes it as fractions when that is safe."""
    def put(path, value):
        for key in reversed(path):
            value = {key: value}
        r.change = merge(r.change, value)

    now = f"{size[0]}x{size[1]}" if size else "an unknown detect size"
    for path, value in pixels.places(cam):
        if value in (None, "", []):
            continue
        where, shapes = ".".join(map(str, path)), pixels.polygons(value)
        if any(pixels.numbers(p) is None for p in shapes):
            r.add("config", f"{where} can't be read as a polygon")
        elif not any(map(pixels.in_pixels, shapes)):
            continue
        elif size and any(pixels.in_pixels(p) and pixels.outside(p, size) for p in shapes):
            r.add("pixels", f"{where} goes outside {now}: it was drawn for another size, draw it again")
        else:
            r.add("pixels", f"{where} is in pixels: right only for {now}")
            if size:
                new = [pixels.fractions(p, size) if pixels.in_pixels(p) else p for p in shapes]
                put(path, new if isinstance(value, list) and len(new) > 1 else new[0])
    for path, value in pixels.areas(cam):
        share = value / (size[0] * size[1]) if size else None
        if share and share >= 1 and path[-1] == "max_area":
            continue  # larger than the picture: no limit at all, at any size below
        r.add("pixels", f"{'.'.join(map(str, path))} is in pixels: right only for {now}")
        if share and share < 1:
            put(path, float(f"{share:.6f}"))
    if not size and any(kind == "pixels" for kind, _ in r.findings):
        r.notes.append("set detect.width and height, or give the stream sizes, to convert the pixels")
