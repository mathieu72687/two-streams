"""Draws the pictures of the README: python3 docs/img/draw.py (needs PyYAML, like the tool)

hero-*.svg   the two streams; the frames are to scale, 1 for 10
mask-*.svg   a mask in pixels before and after the detect size changes, converted by twostreams/pixels.py
cost-*.svg   the chart, from bench/results.json
letters.json display text (typeface: Archivo, SIL Open Font License) as outlines: no font to load
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "bench")]
from bench import show  # noqa: E402
from twostreams.config import read  # noqa: E402
from twostreams.pixels import fractions, numbers  # noqa: E402

LETTERS = json.loads((HERE / "letters.json").read_text())
THEMES = {
    "dark": dict(bg="#0B0D0E", panel="#121516", hair="#262B2D", text="#ECEAE4", muted="#8A9294",
                 signal="#FF6A3D", second="#7FB2C4"),
    "light": dict(bg="#F6F4EE", panel="#FFFFFF", hair="#D9D5CA", text="#15181A", muted="#666D70",
                  signal="#D9480F", second="#2F6F86"),
}


def num(v):
    return f"{v:.1f}".rstrip("0").rstrip(".") if isinstance(v, float) else str(v)


def text(x, y, s, fill, size=24, extra=""):
    return f'<text x="{num(x)}" y="{num(y)}" fill="{fill}" font-size="{size}" {extra}>{s}</text>'


def display(s, x, y, fill):
    out = ""
    for part in [s] if s in LETTERS else s:
        out += f'<path transform="translate({num(x)} {num(y)})" fill="{fill}" d="{LETTERS[part]["d"]}"/>'
        x += LETTERS[part]["width"] + 1
    return out, x


def page(name, theme, h, title, style, body):
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 {h}" role="img" aria-labelledby="t">'
           f'<title id="t">{title}</title><style>'
           "text{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;white-space:pre}"
           f"{style}@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style>"
           f'<rect width="1200" height="{h}" rx="18" fill="{THEMES[theme]["bg"]}"/>{body}</svg>\n')
    (HERE / f"{name}-{theme}.svg").write_text(svg, encoding="utf-8")


# ---------------------------------------------------------------- hero
def hero(theme):
    c = THEMES[theme]
    y1, y2, pitch, beat = 300, 500, 320, 4   # one frame of each stream every `beat` seconds
    end = 1050                               # centre of the disk and of the eye

    def bytes_in(w, h, rows, color, width):
        """A frame that nobody opened: rows of dashes, not a picture."""
        out = ""
        for r in range(rows):
            y = -h / 2 + h * (r + 1) / (rows + 1)
            dash = " ".join(num(float(4 + (r * 7 + k * 5) % 17) * w / 256) for k in range(7))
            out += (f'<path d="M{num(-w * .42)} {num(y)}H{num(w * .42)}" stroke="{color}" stroke-width="{width}" '
                    f'stroke-dasharray="{dash}"/>')
        return out

    big = (f'<g id="b"><rect x="-128" y="-72" width="256" height="144" rx="4" fill="{c["panel"]}" '
           f'stroke="{c["muted"]}" stroke-width="2"/>{bytes_in(256, 144, 7, c["hair"], 6)}</g>')
    small = (f'<g id="s"><rect x="-32" y="-18" width="64" height="36" rx="3" fill="{c["panel"]}" '
             f'stroke="{c["signal"]}" stroke-width="2.5"/>{bytes_in(64, 36, 3, c["signal"], 3)}</g>')
    row = lambda i, y, x0: "".join(f'<use href="#{i}" x="{x0 + k * pitch}" y="{y}"/>' for k in range(-1, 3))

    # The rest position is also the first frame of the loop.
    style = (f"@keyframes go{{to{{transform:translateX({pitch}px)}}}}.go{{animation:go {beat}s linear infinite}}"
             "@keyframes turn{to{transform:rotate(360deg)}}"
             f".turn{{transform-origin:{end}px {y1}px;animation:turn {3 * beat}s linear infinite}}"
             # a small frame reaches the eye when half of the beat has passed
             "@keyframes gaze{0%,12%{transform:none}42%,52%{transform:translateX(-20px)}80%,100%{transform:none}}"
             "@keyframes wide{0%,46%{transform:none}58%{transform:scale(1.28)}88%,100%{transform:none}}"
             f".gaze{{animation:gaze {beat}s ease-in-out infinite}}"
             f".wide{{transform-origin:{end}px {y2}px;animation:wide {beat}s ease-in-out infinite}}")

    lens = "".join(f'<circle cx="80" cy="400" r="{r}" fill="{f}" stroke="{c["hair"]}" stroke-width="2"/>'
                   for r, f in ((184, c["panel"]), (150, c["bg"]), (112, c["panel"]), (70, c["bg"])))
    lens += f'<path d="M30 352A70 70 0 0 1 98 332" fill="none" stroke="{c["second"]}" stroke-width="4" stroke-linecap="round"/>'

    disk = f'<circle cx="{end}" cy="{y1}" r="108" fill="{c["panel"]}" stroke="{c["muted"]}" stroke-width="2"/>'
    disk += "".join(f'<circle cx="{end}" cy="{y1}" r="{r}" fill="none" stroke="{c["hair"]}" stroke-width="2"/>'
                    for r in range(40, 104, 12))
    disk += (f'<g class="turn"><path d="M{end} {y1 - 88}A88 88 0 0 1 {end + 88} {y1}" fill="none" '
             f'stroke="{c["second"]}" stroke-width="4" stroke-linecap="round"/>'
             f'<path d="M{end} {y1 + 64}A64 64 0 0 1 {end - 64} {y1}" fill="none" '
             f'stroke="{c["second"]}" stroke-width="4" stroke-linecap="round"/></g>'
             f'<circle cx="{end}" cy="{y1}" r="14" fill="{c["bg"]}" stroke="{c["muted"]}" stroke-width="2"/>')

    lid = f"M{end - 112} {y2}Q{end} {y2 - 112} {end + 112} {y2}Q{end} {y2 + 112} {end - 112} {y2}Z"
    eye = (f'<path d="{lid}" fill="{c["panel"]}" stroke="{c["text"]}" stroke-width="3" stroke-linejoin="round"/>'
           f'<g class="gaze"><circle cx="{end}" cy="{y2}" r="38" fill="none" stroke="{c["signal"]}" stroke-width="3"/>'
           f'<circle class="wide" cx="{end}" cy="{y2}" r="17" fill="{c["signal"]}"/></g>')

    title, _ = display("title", 60, 112, c["text"])
    body = (f'<defs>{big}{small}<clipPath id="a"><rect x="80" y="0" width="{end - 80}" height="640"/></clipPath></defs>'
            f'<path d="M80 {y1}H{end}" stroke="{c["hair"]}" stroke-width="2"/>'
            f'<path d="M80 {y2}H1200" stroke="{c["signal"]}" stroke-width="2"/>'
            f'<g clip-path="url(#a)"><g class="go">{row("b", y1, 410)}</g><g class="go">{row("s", y2, 490)}</g></g>'
            f'{lens}{disk}{eye}{title}'
            + text(300, 204, "2560 × 1440  to disk, never decoded", c["muted"])
            + text(300, 562, "640 × 360  decoded, for the detector", c["signal"]))
    page("hero", theme, 620, "One camera, two streams. Large sealed frames go straight to a disk. "
         "Small frames go to an eye, which looks at each one.", style, body)


# ---------------------------------------------------------------- a mask in pixels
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
         "Written as fractions, it covers the tree again.", "", body)
    print("mask covers", [pct(m, w, h) for _, w, h, m, *_ in columns])


# ---------------------------------------------------------------- the benchmark
def cost(theme):
    c = THEMES[theme]
    r = json.loads((ROOT / "bench/results.json").read_text())
    j = r["jobs"]
    copy = j["record_main"]["median"]
    x0, scale = 60, 1080 / 90
    body = ""
    rows = [(74, "one stream for both", j["look_main"], c["muted"]), (238, "two streams", j["look_sub"], c["signal"])]
    for x in range(0, 91, 15):
        body += f'<path d="M{num(x0 + x * scale)} 60V400" stroke="{c["hair"]}" stroke-width="1.5"/>'
        body += text(x0 + x * scale, 432, x, c["muted"], 22, 'text-anchor="middle"')
    for y, name, job, color in rows:
        w = job["median"] * scale
        body += text(x0, y + 18, name, c["text"], 26, f'style="paint-order:stroke" stroke="{c["bg"]}" stroke-width="10"')
        body += f'<rect x="{x0}" y="{y + 38}" width="{num(w)}" height="76" fill="{color}"/>'
        body += f'<rect x="{num(x0 + w)}" y="{y + 38}" width="{num(copy * scale)}" height="76" fill="{c["second"]}"/>'
        a, b = (x0 + (job[k] + copy) * scale for k in ("min", "max"))
        body += f'<path d="M{num(a)} {y + 126}H{num(b)}M{num(a)} {y + 120}v12M{num(b)} {y + 120}v12" stroke="{c["text"]}" stroke-width="2"/>'
        label = f"{job['median'] + copy:.1f}"
        if w > 400:
            d, end = display(label, x0 + 24, y + 96, c["bg"])
            body += d + text(end + 14, y + 96, "ms", c["bg"], 26)
        else:
            d, end = display(label, x0 + w + 34, y + 96, c["text"])
            body += d + text(end + 14, y + 96, "ms", c["text"], 26)
    ratio = j["look_main"]["median"] / j["look_sub"]["median"]
    note = [f"decoding and shrinking: {ratio:.0f} times less", f"recording: {copy:.2f} ms, the thin blue edge"]
    for i, s in enumerate(note):
        body += text(400, 300 + 34 * i, s, (c["signal"], c["second"])[i], 24,
                     f'style="paint-order:stroke" stroke="{c["bg"]}" stroke-width="10"')
    body += text(x0, 474, "processor ms per second of video", c["muted"], 24)
    body += text(1140, 474, f"|-| fastest to slowest of {r['runs']} runs", c["muted"], 22, 'text-anchor="end"')
    page("cost", theme, 506, "Processor time per second of video, measured by bench/bench.py", "", body)
    if theme == "dark":
        print(show(r))


for t in THEMES:
    hero(t)
    mask(t)
    cost(t)
