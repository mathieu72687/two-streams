"""Masks, zones and areas written in pixels of the detect picture, and how to write them as fractions.

Frigate reads a polygon as pixels as soon as one number is above 1. Those pixels belong to one detect size:
change the size, and the same numbers cover another part of the picture.
"""
from .config import section


def numbers(text):
    """[x, y, x, y...], or None if this isn't a polygon."""
    try:
        n = [float(p) for p in str(text).split(",") if p.strip()]
    except ValueError:
        return None
    return n if len(n) >= 6 and len(n) % 2 == 0 else None


def polygons(value):
    """A mask is a string, a list of strings, or (zones, old configs) a list of points."""
    if not isinstance(value, list):
        return [value]
    if all(str(v).count(",") >= 5 for v in value):
        return value
    return [",".join(str(v) for v in value)]


def in_pixels(polygon):
    n = numbers(polygon)
    return bool(n) and max(n) > 1


def outside(polygon, size):
    """Drawn for a larger picture than this one? One pixel of tolerance."""
    n = numbers(polygon)
    return max(n[0::2]) > size[0] + 1 or max(n[1::2]) > size[1] + 1


def fractions(polygon, size):
    n = numbers(polygon)
    return ",".join(f"{min(1, v / size[i % 2]):.3f}".rstrip("0").rstrip(".") for i, v in enumerate(n))


def places(camera):
    """Every (path in the YAML, value) of this camera that holds polygons."""
    found = [(("motion", "mask"), section(camera, "motion").get("mask")),
             (("objects", "mask"), section(camera, "objects").get("mask"))]
    for label, f in section(camera, "objects", "filters").items():
        found.append((("objects", "filters", label, "mask"), section({"f": f}, "f").get("mask")))
    for zone, z in section(camera, "zones").items():
        found.append((("zones", zone, "coordinates"), section({"z": z}, "z").get("coordinates")))
    for path, value in found:
        if isinstance(value, dict):  # named masks, the current way of writing them
            for name, m in value.items():
                if isinstance(m, dict):
                    yield path + (name, "coordinates"), m.get("coordinates")
                else:
                    yield path + (name,), m
        else:
            yield path, value


def areas(camera):
    """Every min_area and max_area written as a number of pixels."""
    for label, f in section(camera, "objects", "filters").items():
        for key in ("min_area", "max_area"):
            v = section({"f": f}, "f").get(key)
            if isinstance(v, (int, float)) and v > 1:
                yield ("objects", "filters", label, key), v
