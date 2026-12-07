#!/usr/bin/env python3
"""Add GitHub-style labels to a Platane/snk snake SVG so it reads as a contribution calendar (stdlib only).

Adds month names across the top (at the week column containing the 1st), Mon / Wed / Fri down the left,
and a "Less [] [] [] [] [] More" legend, all drawn as crisp 3x5 pixel-font paths so no web font is needed.
The snake and cell animations are untouched. If the SVG does not look like a snk grid the file is left as is.

  python3 scripts/calendar_labels.py dist/snake-dark.svg dist/snake-light.svg [--end YYYY-MM-DD]

The last grid column is the week containing --end (default: today, UTC; env CALENDAR_END also works).
Files with "light" in the name get dark text, the rest get the night-sky text colour.
"""
import argparse, datetime as dt, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mountains import FONT, MONTHS

PX = 2                                  # one font pixel = 2 svg units; glyph 6 x 10
GW, GH = 3 * PX, 5 * PX

def glyph_path(text, x, y):
    d, cx = [], x
    for ch in text.upper():
        g = FONT.get(ch, FONT[" "])
        for i, b in enumerate(g):
            if b == "1":
                d.append(f"M{cx + (i % 3) * PX:g} {y + (i // 3) * PX:g}h{PX}v{PX}h-{PX}z")
        cx += 4 * PX
    return "".join(d)

def text_w(text):
    return len(text) * 4 * PX - PX

def process(path, end, color):
    s = open(path).read()
    if 'id="cal-labels"' in s:
        return "already labelled"
    m = re.search(r"<svg\b[^>]*>", s)
    # class ids are base36 (c0..c9, ca, cb, ...), so \d would drop the last columns
    cells = re.findall(r'<rect class="c(?: [0-9a-z]+)?" x="(-?[\d.]+)" y="(-?[\d.]+)"', s)
    if not m or len(cells) < 28:
        return "not a snk grid, skipped"
    xs = sorted({float(x) for x, _ in cells}); ys = sorted({float(y) for _, y in cells})
    pitch = min(b - a for a, b in zip(xs, xs[1:])) if len(xs) > 1 else 16
    ncols, nrows = int(round((xs[-1] - xs[0]) / pitch)) + 1, int(round((ys[-1] - ys[0]) / pitch)) + 1
    if nrows != 7:
        return "grid is not 7 rows, skipped"
    pal = dict(re.findall(r"--c(\d):(#[0-9a-fA-F]{3,8})", s))
    levels = [pal.get(str(i)) for i in range(5)]
    if not all(levels):
        return "palette not found, skipped"
    cm = re.search(r"\.c\{[^}]*;width:(\d+)px", s)
    cell = float(cm.group(1)) if cm else 12.0
    last_sun = end - dt.timedelta(days=(end.weekday() + 1) % 7)
    first_sun = last_sun - dt.timedelta(days=7 * (ncols - 1))

    parts = []                                          # (fill, path)
    # months: the column whose week holds the 1st; first partial month only if it spans 3+ columns
    marks, d = [], dt.date(first_sun.year, first_sun.month, 1)
    while d <= last_sun + dt.timedelta(days=6):
        col = (d - first_sun).days // 7
        if d < first_sun:
            col = 0 if (dt.date(d.year + (d.month == 12), d.month % 12 + 1, 1) - first_sun).days >= 21 else -1
        if 0 <= col < ncols and d <= end:
            marks.append((col, MONTHS[d.month - 1]))
        d = dt.date(d.year + (d.month == 12), d.month % 12 + 1, 1)
    top_y = ys[0] - 14
    md, last = [], -9
    for col, name in marks:
        if col - last >= 3:
            md.append(glyph_path(name, xs[0] + col * pitch, top_y)); last = col
    wd = [glyph_path(n, xs[0] - 7 - text_w(n), ys[0] + r * pitch + (cell - GH) / 2) for n, r in (("MON", 1), ("WED", 3), ("FRI", 5))]
    parts.append((color, "".join(md + wd)))
    # legend, right aligned to the grid, below it
    right = xs[-1] + cell
    ly = ys[-1] + cell + 8
    sq, gap = 10, 3
    x_more = right - text_w("MORE")
    x_sq = x_more - 6 - (5 * sq + 4 * gap)
    x_less = x_sq - 6 - text_w("LESS")
    parts.append((color, glyph_path("LESS", x_less, ly) + glyph_path("MORE", x_more, ly)))
    squares = "".join(f'<rect x="{x_sq + i * (sq + gap):g}" y="{ly:g}" width="{sq}" height="{sq}" rx="2" fill="{levels[i]}"/>' for i in range(5))

    g = ('<g id="cal-labels" shape-rendering="crispEdges">' + "".join(f'<path fill="{c}" d="{p}"/>' for c, p in parts) + squares + "</g>")
    left, topv = xs[0] - 7 - text_w("MON") - 8, top_y - 6
    # Union of the labels, every cell (css width included), the eaten-cell stack,
    # and the snake head's whole travel. A tight box clips the last week and
    # parks the snake just outside the frame.
    box = [left, topv, right + 8, ly + sq + 6]
    def include(x0, y0, x1, y1):
        box[0] = min(box[0], x0); box[1] = min(box[1], y0)
        box[2] = max(box[2], x1); box[3] = max(box[3], y1)
    include(xs[0], ys[0], xs[-1] + cell, ys[-1] + cell)
    style_m = re.search(r"<style>(.*?)</style>", s, re.S)
    style = style_m.group(1) if style_m else ""
    trans = [(float(a), float(b)) for a, b in re.findall(r"translate\(([-\d.]+)px,\s*([-\d.]+)px\)", style)]
    txs = [t[0] for t in trans] or [0.0]
    tys = [t[1] for t in trans] or [0.0]
    for attrs in re.findall(r"<rect\b([^>]*)/?>", s):
        cls_m = re.search(r'class="([^"]+)"', attrs)
        kind = cls_m.group(1).split()[0] if cls_m else ""
        def num(name, attrs=attrs):
            m = re.search(rf'\b{name}="([^"]+)"', attrs)
            return float(m.group(1)) if m else None
        x, y = num("x") or 0.0, num("y") or 0.0
        rw, rh = num("width"), num("height")
        if kind == "u" and rw and rh:
            include(x, y, x + rw, y + rh)
        elif kind == "s" and rw and rh:
            include(x + min(txs), y + min(tys), x + rw + max(txs), y + rh + max(tys))
    pad = 16
    vb = (box[0] - pad, box[1] - pad, box[2] - box[0] + 2 * pad, box[3] - box[1] + 2 * pad)
    tag = re.sub(r'viewBox="[^"]*"', f'viewBox="{vb[0]:g} {vb[1]:g} {vb[2]:g} {vb[3]:g}"', m.group(0), count=1)
    tag = re.sub(r'(?<![-\w])width="[^"]*"', f'width="{vb[2]:g}"', tag, count=1)
    tag = re.sub(r'(?<![-\w])height="[^"]*"', f'height="{vb[3]:g}"', tag, count=1)
    if "role=" not in tag:
        tag = tag[:-1] + ' role="img" aria-label="Contribution calendar for the last year: each square is a day, darker to lighter means more contributions. A snake eats the squares.">'
    first_rect = s.index("<rect", m.end())
    s = s[:m.start()] + tag + s[m.end():first_rect] + g + s[first_rect:]
    open(path, "w").write(s)
    return f"labelled {ncols} weeks {first_sun} .. {last_sun}, {len(marks)} months"

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+")
    ap.add_argument("--end", default=os.environ.get("CALENDAR_END"))
    a = ap.parse_args()
    end = dt.date.fromisoformat(a.end) if a.end else dt.datetime.now(dt.timezone.utc).date()
    for f in a.files:
        try:
            color = "#57606a" if "light" in os.path.basename(f) else "#8b98b8"
            print(f"{f}: {process(f, end, color)}")
        except Exception as e:                       # never break the workflow over cosmetics
            print(f"{f}: skipped ({e})", file=sys.stderr)

if __name__ == "__main__":
    main()
