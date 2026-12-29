"""two-streams config.yml [--streams streams.yml]: prints, never writes, never connects."""
import argparse
import sys

import yaml

from .check import check
from .config import Unreadable, read, read_streams


def million(v):
    return f"{v / 1e6:.1f}"


def show(reports, extra=()):
    lines = []
    for r in reports:
        lines.append(f"\n{r.name}")
        lines += [f"  {kind:<7} {sentence}" for kind, sentence in r.findings] or ["  ok"]
        lines += [f"  note    {n}" for n in r.notes]
        if r.before and r.after != r.before:
            lines.append(f"  decoded {million(r.before)} -> {million(r.after)} million pixels per second (estimate)")
        elif r.before:
            lines.append(f"  decoded {million(r.before)} million pixels per second (estimate)")
    known = [r for r in reports if r.before]
    if known:
        a, b = sum(r.before for r in known), sum(r.after for r in known)
        lines.append(f"\nTotal for {len(known)} of {len(reports)} cameras: {million(a)} -> {million(b)} "
                     "million decoded pixels per second (estimate)")
    lines += [f"\n{e}" for e in extra]
    change = {r.name: r.change for r in reports if r.change}
    if change:
        lines.append("\n# Proposed change. Merge it by hand, look at the picture, then restart Frigate.")
        lines.append(yaml.safe_dump({"cameras": change}, sort_keys=False, width=1000).rstrip())
    return "\n".join(lines).lstrip("\n")


def main(argv=None):
    p = argparse.ArgumentParser(prog="two-streams", description="Finds the cameras of a Frigate config that "
                                "decode full-size video only to shrink it. Reads files, prints, changes nothing.")
    p.add_argument("config", help="your Frigate config")
    p.add_argument("--streams", help="sizes of the streams of each camera (see examples/streams.yml)")
    a = p.parse_args(argv)
    try:
        config = read(a.config)
        streams = read_streams(a.streams) if a.streams else {}
    except Unreadable as e:
        print(e, file=sys.stderr)
        return 2
    reports = check(config, streams)
    if not reports:
        print(f"{a.config}: no enabled camera", file=sys.stderr)
        return 2
    names = config["cameras"]
    print(show(reports, [f"{n} is in {a.streams} but not in the config" for n in streams if n not in names]))
    return 1 if any(r.findings for r in reports) else 0


if __name__ == "__main__":
    sys.exit(main())
