"""Reads the two input files. Nothing here opens a network connection or writes a file."""
import re
from dataclasses import dataclass

import yaml


class Unreadable(Exception):
    """The file can't be understood; the message says why."""


@dataclass(frozen=True)
class Video:
    """One stream of a camera, as its settings page describes it."""
    width: int
    height: int
    fps: float
    path: str = ""

    @property
    def rate(self):
        """Pixels a decoder has to produce each second."""
        return self.width * self.height * self.fps


def read(path):
    try:
        with open(path, encoding="utf-8") as f:
            data = yaml.safe_load(f)
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as e:
        raise Unreadable(f"{path}: {e}") from None
    if not isinstance(data, dict):
        raise Unreadable(f"{path}: expected a YAML file with keys, such as `cameras:`")
    return data


def read_streams(path):
    """{camera: {"main": Video, "sub": Video}} from the small file you write yourself."""
    out = {}
    for name, entry in read(path).items():
        if not isinstance(entry, dict) or not set(entry) <= {"main", "sub"}:
            raise Unreadable(f"{path}: {name} should have `main` and `sub`, nothing else")
        out[name] = {which: video(v, f"{path}: {name}.{which}") for which, v in entry.items()}
    return out


def video(value, where):
    """`2560x1440@25`, or `{size: 2560x1440@25, path: rtsp://...}`."""
    path = ""
    if isinstance(value, dict):
        value, path = value.get("size"), str(value.get("path") or "")
    m = re.fullmatch(r"\s*(\d+)\s*[xX×]\s*(\d+)\s*@\s*(\d+(?:\.\d+)?)\s*", str(value))
    if not m or not (int(m[1]) and int(m[2]) and float(m[3])):
        raise Unreadable(f"{where}: write the size as 2560x1440@25, not {value!r}")
    return Video(int(m[1]), int(m[2]), float(m[3]), path)


def section(d, *keys):
    """The dict at d[keys...], or {} when it is missing, empty or not a dict."""
    for k in keys:
        d = d.get(k) if isinstance(d, dict) else None
    return d if isinstance(d, dict) else {}


def merge(base, over):
    """Camera settings win over global ones. Lists are replaced, not joined."""
    out = dict(base)
    for k, v in over.items():
        out[k] = merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


RESTREAM = re.compile(r"rtsp://(?:127\.0\.0\.1|localhost):8554/([^?#]+)")


def source(path, go2rtc):
    """What a path really opens: follows Frigate's own restream back to the camera, drops the login."""
    path = str(path)
    for _ in range(5):  # a restream may point to another one, or to itself
        m = RESTREAM.match(path)
        entry = go2rtc.get(m[1]) if m else None
        entry = entry[0] if isinstance(entry, list) and entry else entry
        if not isinstance(entry, str):
            break
        path = entry
    path = path.removeprefix("ffmpeg:").split("#")[0]
    return re.sub(r"^(\w+://).*@", r"\1", path)


SECRET = re.compile(r"\{FRIGATE_\w+\}")  # a name that Frigate replaces, not a password


def redact(path):
    """The same address, safe to print."""
    def hide(m):
        return m[0] if SECRET.fullmatch(m[2]) else m[1] + "***"
    path = re.sub(r"(://[^:/@]*:)(.*)(?=@)", hide, str(path))
    return re.sub(r"(?i)([?&](?:password|passwd|pwd|pass|token|auth)=)([^&#]*)", hide, path)
