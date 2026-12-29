"""Draws mask-light.svg and mask-dark.svg for the README: python3 docs/img/draw.py (needs PyYAML, like the tool)

A mask in pixels before and after the detect size changes, converted by twostreams/pixels.py.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from twostreams.config import read  # noqa: E402
from twostreams.pixels import fractions, numbers  # noqa: E402

THEMES = {
    "dark": dict(bg="#0B0D0E", panel="#121516", hair="#262B2D", text="#ECEAE4", muted="#8A9294",
                 signal="#FF6A3D", second="#7FB2C4"),
    "light": dict(bg="#F6F4EE", panel="#FFFFFF", hair="#D9D5CA", text="#15181A", muted="#666D70",
                  signal="#D9480F", second="#2F6F86"),
}


def num(v):
    return f"{v:.1f}".rstrip("0").rstrip(".") if isinstance(v, float) else str(v)


def text(x, y, s, fill, size=24):
    return f'<text x="{num(x)}" y="{num(y)}" fill="{fill}" font-size="{size}">{s}</text>'


def page(name, theme, h, title, body):
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 {h}" role="img" aria-labelledby="t">'
           f'<title id="t">{title}</title><style>'
           "text{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;white-space:pre}"
           "</style>"
           f'<rect width="1200" height="{h}" rx="18" fill="{THEMES[theme]["bg"]}"/>{body}</svg>\n')
    (HERE / f"{name}-{theme}.svg").write_text(svg, encoding="utf-8")


def covered(mask, w, h, step=4):
    """Share of a w x h picture inside the polygon."""
    p = list(zip(mask[0::2], mask[1::2]))
    hits = total = 0
    for x in range(step // 2, w, step):
        for y in range(step // 2, h, step):
            inside = False
            for (x1, y1), (x2, y2) in zip(p, p[1:] + p[:1]):
                if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
                    inside = not inside
            hits += inside
            total += 1
    return hits / total


def mask(theme):
    c = THEMES[theme]
    written = read(ROOT / "examples/frigate.yml")["cameras"]["cam_a"]["motion"]["mask"]["tree"]["coordinates"]
    pixels = numbers(written)
    share = numbers(fractions(written, (1280, 720)))
    scaled = [v * (640, 360)[i % 2] for i, v in enumerate(share)]
    k = 440 / 1280                                   # the same scale for the three pictures

    def picture(x, y, w, h, m, color):
        f = w / 1280                                 # the scene shrinks with the detect size
        scene = (f'<path d="M0 560L1280 500" stroke="{c["hair"]}" stroke-width="6"/>'
                 f'<path d="M235 545V300" stroke="{c["muted"]}" stroke-width="14"/>'
                 f'<circle cx="235" cy="200" r="118" fill="none" stroke="{c["muted"]}" stroke-width="8"/>'
                 f'<circle cx="172" cy="248" r="62" fill="none" stroke="{c["muted"]}" stroke-width="8"/>'
                 f'<circle cx="310" cy="252" r="58" fill="none" stroke="{c["muted"]}" stroke-width="8"/>'
                 f'<g fill="none" stroke="{c["text"]}" stroke-width="16" stroke-linecap="round" stroke-linejoin="round">'
                 '<circle cx="690" cy="330" r="30"/><path d="M688 372L680 460L640 545M680 460L722 540M650 430L686 392L728 436"/></g>')
        shape = "M" + "L".join(f"{num(a * k)} {num(b * k)}" for a, b in zip(m[0::2], m[1::2])) + "Z"
        return (f'<g transform="translate({x} {y})"><rect width="{num(w * k)}" height="{num(h * k)}" rx="3" fill="{c["panel"]}"/>'
                f'<g transform="scale({k * f:.4f})">{scene}</g>'
                f'<rect width="{num(w * k)}" height="{num(h * k)}" rx="3" fill="none" stroke="{c["muted"]}" stroke-width="2"/>'
                f'<path d="{shape}" fill="{color}" fill-opacity=".3" stroke="{color}" stroke-width="3" stroke-linejoin="round"/></g>')

    pct = lambda m, w, h: f"{100 * covered(m, w, h):.0f} %"
    columns = [(50, 1280, 720, pixels, c["second"], ["detect 1280 × 720", "mask in pixels"], "the tree"),
               (570, 640, 360, pixels, c["signal"], ["detect 640 × 360", "same numbers"], "the walker too"),
               (900, 640, 360, scaled, c["second"], ["detect 640 × 360", "as fractions"], "the tree again")]
    body = ""
    for x, w, h, m, color, head, tail in columns:
        body += text(x, 64, head[0], c["text"]) + text(x, 98, head[1], c["muted"])
        body += picture(x, 136, w, h, m, color)
        body += text(x, 432, "covers " + pct(m, w, h), color, 26) + text(x, 466, tail, c["muted"])
    page("mask", theme, 510, "The same mask in pixels covers the tree at 1280 by 720, and the walker too at 640 by 360. "
         "Written as fractions, it covers the tree again.", body)
    print("mask covers", [pct(m, w, h) for _, w, h, m, *_ in columns])


for t in THEMES:
    mask(t)
