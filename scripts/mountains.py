#!/usr/bin/env python3
"""Pixel-art contribution mountains for the camoleary17 profile README (stdlib only).

Each of the last 52 weeks is a granite peak whose height follows that week's
contributions; quiet weeks stay as a simple hill line. Night sky, moon and a
handful of stars use the same palette as the climb-buddy night Half Dome footer.
Kip, the climb-buddy goat, grazes along the hills and climbs the real peaks
(SMIL animation planned from the generated terrain; disable with --no-kip).

Data sources (first that applies):
  --json FILE        list of {"date": "YYYY-MM-DD", "count": N}
  --simulate busy    synthetic busy year (preview of how it grows)
  --simulate empty   a year of zeros
  GITHUB_TOKEN env   GitHub GraphQL contributionsCollection (used by the Action)
  otherwise          public https://github.com/users/<user>/contributions page
"""
import argparse, datetime as dt, json, math, os, random, re, sys, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import kip_sprites            # Kip's climb-buddy frames (base64 PNG); optional
except ImportError:
    kip_sprites = None

W, H, S = 214, 60, 4           # logical pixels, scale -> 856 x 240 (bottom rows hold the month axis)
WEEKS = 52
PAGE = (13, 17, 23)

# palette sampled from the footer-night art
SKY_TOP, SKY_LOW = (13, 18, 34), (31, 48, 92)
MOON, MOON_SH, MOON_CR = (238, 240, 222), (212, 218, 202), (198, 204, 188)
STAR = [(236, 240, 255), (255, 244, 214), (190, 210, 255)]
ROCK_RIM_L, ROCK_L = (101, 120, 175), (79, 93, 143)
ROCK_RIM_R, ROCK_R = (57, 72, 106), (43, 58, 91)
SNOW_L, SNOW_R = (206, 214, 238), (150, 165, 205)
HILL_RIM, HILL, HILL_D = (61, 83, 60), (40, 58, 37), (24, 52, 44)
PINE, PINE_L = (14, 34, 27), (24, 52, 44)
GROUND = (17, 41, 35)
TEXT, ACCENT = (139, 148, 158), (255, 122, 58)
AXIS, TICK = (139, 152, 184), (62, 76, 112)      # month labels (#8b98b8) and tick marks
MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]


# ---------------------------------------------------------------- data
def fetch_graphql(user, token):
    q = """query($login:String!){user(login:$login){contributionsCollection{contributionCalendar{
           weeks{contributionDays{date contributionCount}}}}}}"""
    req = urllib.request.Request("https://api.github.com/graphql",
        data=json.dumps({"query": q, "variables": {"login": user}}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json",
                 "User-Agent": "profile-mountains"})
    d = json.load(urllib.request.urlopen(req, timeout=30))
    if d.get("errors"):
        raise SystemExit(f"GraphQL error: {d['errors']}")
    weeks = d["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    return [{"date": x["date"], "count": x["contributionCount"]} for w in weeks for x in w["contributionDays"]]

def fetch_public(user):
    req = urllib.request.Request(f"https://github.com/users/{user}/contributions", headers={"User-Agent": "profile-mountains"})
    html = urllib.request.urlopen(req, timeout=30).read().decode()
    tips = {}
    for m in re.finditer(r'<tool-tip[^>]*for="([^"]+)"[^>]*>([^<]*)</tool-tip>', html):
        n = re.match(r"(\d+) contribution", m.group(2))
        tips[m.group(1)] = int(n.group(1)) if n else 0
    days = [{"date": m.group(1), "count": tips.get(m.group(2), 0)}
            for m in re.finditer(r'<td[^>]*data-date="(\d{4}-\d{2}-\d{2})"[^>]*id="([^"]+)"', html)]
    if not days:
        raise SystemExit("no contribution cells found")
    return days

def simulate_busy(seed=3):
    rng = random.Random(seed)
    today = dt.date.today()
    out = []
    for i in range(365):
        d = today - dt.timedelta(days=364 - i)
        ramp = i / 365                        # gets busier through the year
        c = 0 if rng.random() > 0.25 + 0.55 * ramp else int(rng.expovariate(1 / (1 + 5 * ramp)))
        out.append({"date": d.isoformat(), "count": c})
    return out

def weekly(days):
    """-> (52 weekly totals, grand total, last date). Week 51 ends on the last date."""
    days = sorted(days, key=lambda x: x["date"])
    if not days:
        return [0] * WEEKS, 0, dt.date.today()
    end = dt.date.fromisoformat(days[-1]["date"])
    totals = [0] * WEEKS
    total = 0
    for x in days:
        age = (end - dt.date.fromisoformat(x["date"])).days
        w = WEEKS - 1 - age // 7
        if 0 <= w < WEEKS:
            totals[w] += x["count"]
            total += x["count"]
    return totals, total, end


# ---------------------------------------------------------------- tiny 3x5 pixel font
FONT = {
 "0": "111101101101111", "1": "010110010010111", "2": "111001111100111", "3": "111001111001111",
 "4": "101101111001001", "5": "111100111001111", "6": "111100111101111", "7": "111001010010010",
 "8": "111101111101111", "9": "111101111001111", "A": "010101111101101", "B": "110101110101110",
 "C": "011100100100011", "E": "111100110100111", "H": "101101111101101", "I": "111010010010111",
 "L": "100100100100111", "M": "101111111101101", "N": "110101101101101", "O": "010101101101010",
 "R": "110101110101101", "S": "011100010001110", "T": "111010010010010", "U": "101101101101111",
 "W": "101101111111101", "K": "101101110101101", "Y": "101101010010010", "F": "111100110100100",
 "J": "001001001101010", "D": "110101101101110", "G": "011100101101011", "P": "110101110100100", "V": "101101101101010",
 " ": "000000000000000", "-": "000000111000000", "·": "000000010000000",
}

def text_rects(s, x, y, color, px=0.7):
    out = []
    cx = x
    for ch in s.upper():
        g = FONT.get(ch, FONT[" "])
        for i, b in enumerate(g):
            if b == "1":
                out.append((cx + (i % 3) * px, y + (i // 3) * px, px, px, color))
        cx += 4 * px
    return out, cx - x

def text_width(s, px=0.7):
    return len(s) * 4 * px - px


# ---------------------------------------------------------------- scene
def lerp(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))

class Layer:
    def __init__(self):
        self.px = {}
    def set(self, x, y, c):
        if 0 <= x < W and 0 <= y < H:
            self.px[(x, y)] = c
    def svg(self, attrs=""):
        by = {}
        for y in range(H):
            x = 0
            while x < W:
                c = self.px.get((x, y))
                if c is None:
                    x += 1
                    continue
                x2 = x
                while x2 + 1 < W and self.px.get((x2 + 1, y)) == c:
                    x2 += 1
                by.setdefault(c, []).append(f"M{x} {y}h{x2 - x + 1}v1h-{x2 - x + 1}z")
                x = x2 + 1
        paths = "".join(f'<path fill="#{c[0]:02x}{c[1]:02x}{c[2]:02x}" d="{"".join(d)}"/>' for c, d in by.items())
        return f"<g{attrs}>{paths}</g>"

# ---------------------------------------------------------------- Kip the goat
# The route is planned from the generated terrain `surf` (top pixel row of the walkable
# surface per column): Kip grazes on the hills, walks and scrambles up the real slope of
# the Half Dome (or the tallest peak), cheers on the summit, goes over, and comes back.
# Narrow valleys between neighbouring peaks are bridged by leaps, so on a busy year he
# hops along the ridge and visits a few summits instead of diving into every gap.
KIP_X0, KIP_X1, KSTEP = 17.0, 197.0, 0.5      # stay clear of the edge fades
WALK, CLIMB_UP, CLIMB_DN = 10.0, 6.0, 9.0      # logical px per second
OUT_BUDGET, WANDER_BUDGET = 6.0, 7.0          # seconds of travel per leg
FPS = 20

def kip_plan(surf, summit_cx):
    n = int((KIP_X1 - KIP_X0) / KSTEP) + 1
    xs = [KIP_X0 + i * KSTEP for i in range(n)]
    K = 3                                      # close valleys narrower than ~7 px
    dil = [min(surf[max(0, c - K):c + K + 1]) for c in range(W)]
    clo = [max(dil[max(0, c - K):c + K + 1]) for c in range(W)]
    air_col = [surf[c] - clo[c] > 1.6 for c in range(W)]

    def ys(x):                                  # linear between column centres
        c = min(max(x - 0.5, 0), W - 1.001)
        i = int(c)
        return surf[i] + (surf[i + 1] - surf[i]) * (c - i)
    Y = [ys(x) for x in xs]
    air = [air_col[int(x)] for x in xs]
    air[0] = air[-1] = False

    def off_x(x):                               # nudge off steep rock, toward open air
        m = (ys(x + 0.5) - ys(x - 0.5))
        return 0.0                              # feet sit exactly on the surface; Kip is drawn in front of the rock

    def advance(i, step):                       # one move: ground step or a leap across a gap
        face = "R" if step > 0 else "L"
        j = i + step
        if air[j]:
            k = j
            while air[k]:
                k += step
            span = abs(k - i) * KSTEP
            dur = 0.45 + 0.03 * span
            return k, dict(kind="air", dur=dur, x0=xs[i], y0=Y[i], x1=xs[k], y1=Y[k], face=face,
                           arch=min(4.0, 1.2 + 0.3 * span))
        dy = Y[j] - Y[i]
        arc = math.hypot(KSTEP, dy)
        steep = abs(dy) / KSTEP > 1.3
        speed = (CLIMB_UP if dy < 0 else CLIMB_DN) if steep else WALK
        return j, dict(kind="climb" if steep else "walk", dur=arc / speed, x0=xs[i], y0=Y[i],
                       x1=xs[j], y1=Y[j], face=face, arch=0)

    def leg(i0, i1):
        out, i = [], i0
        step = 1 if i1 > i0 else -1
        while i != i1:
            i, sg = advance(i, step)
            out.append(sg)
        return out

    def nearest_ground(i):
        for d in range(n):
            for k in (i - d, i + d):
                if 0 < k < n - 1 and not air[k]:
                    return k
        return i

    def flat_near(target, lo, hi):              # a gentle spot to graze, away from air
        best = None
        for i in range(max(4, lo), min(n - 4, hi)):
            if any(air[i - 3:i + 4]) or abs(Y[i + 3] - Y[i - 3]) > 1.5:
                continue
            if best is None or abs(i - target) < abs(best - target):
                best = i
        return best

    summit = None
    if summit_cx is not None:
        summit = nearest_ground(int((summit_cx - KIP_X0) / KSTEP))
        for d in range(0, 12):                   # stand on the actual apex
            c = [k for k in (summit - d, summit + d) if 0 < k < n - 1 and not air[k]]
            if c:
                summit = min(c, key=lambda k: Y[k])
                break
    if summit is not None:
        over = nearest_ground(min(n - 3, summit + int(9 / KSTEP)))
        if over <= summit + 2:
            over = summit
        budget, far = OUT_BUDGET, summit
    else:
        far = nearest_ground(int((150 - KIP_X0) / KSTEP))
        over, budget = far, WANDER_BUDGET
    i, cost = far, 0.0                           # walk back from the target until the budget is spent
    while cost < budget and i > 8:
        i2, sg = advance(i, -1)
        cost += sg["dur"]
        i = i2
    start = nearest_ground(i)

    def pause(kind, dur, i, face):
        return dict(kind=kind, dur=dur, x0=xs[i], y0=Y[i], x1=xs[i], y1=Y[i], face=face, arch=0)

    segs = [pause("graze", 1.8, start, "L")]
    out_leg = leg(start, summit if summit is not None else far)
    g1 = flat_near(start + int(0.35 * (far - start)), start + 4, far - 6)
    g2 = flat_near(start + int(0.7 * (far - start)), start + 4, far - 6)
    if g1 is not None and g2 is not None and abs(g2 - g1) < 14:
        g2 = None
    def split(legsegs, at, p):                   # insert pause p where the leg passes sample `at`
        res, done = [], at is None
        for sg in legsegs:
            res.append(sg)
            if not done and sg["kind"] != "air" and min(sg["x0"], sg["x1"]) <= xs[at] <= max(sg["x0"], sg["x1"]):
                res.append(p); done = True
        return res
    segs += split(out_leg, g1, pause("graze", 1.8, g1, "R") if g1 is not None else None)
    if summit is not None:
        segs.append(pause("cheer", 1.6, summit, "R"))
        if over != summit:
            segs += leg(summit, over)
            segs.append(pause("idle", 0.6, over, "R"))
            back = leg(over, summit) + leg(summit, start)
        else:
            back = leg(summit, start)
    else:
        segs.append(pause("graze", 2.0, far, "R"))
        back = leg(far, start)
    segs += split(back, g2, pause("graze", 1.6, g2, "L") if g2 is not None else None)
    return xs, segs, off_x

def kip_ticks(segs, off_x):
    total = sum(s["dur"] for s in segs)
    N = int(round(total * FPS))
    T = total
    bounds, t = [], 0.0
    for s in segs:
        bounds.append((t, t + s["dur"], s)); t += s["dur"]
    pos, frames = [], []
    for k in range(N):
        t = k * T / N
        for b0, b1, s in bounds:
            if b0 <= t < b1 + 1e-9:
                break
        u = (t - b0) / max(1e-9, b1 - b0)
        x = s["x0"] + (s["x1"] - s["x0"]) * u
        y = s["y0"] + (s["y1"] - s["y0"]) * u - 4 * u * (1 - u) * s["arch"]
        ox = off_x(s["x0"]) + (off_x(s["x1"]) - off_x(s["x0"])) * u
        pos.append((round((x + ox) * 4) / 4, round((y + 0.35) * 4) / 4))
        kd, tl = s["kind"], t - b0
        if kd == "walk":    f = "walk1" if int(t * 4.5) % 2 == 0 else "walk2"
        elif kd == "climb": f = "climb1" if int(t * 3.5) % 2 == 0 else "climb2"
        elif kd == "air":   f = "leap" if u < 0.5 else "land"
        elif kd == "graze": f = "graze" if (tl % 1.6) < 1.15 else "idle"
        elif kd == "cheer": f = "cheer1" if int(tl * 3) % 2 == 0 else "cheer2"
        else:               f = "idle"
        frames.append((f, s["face"]))
    return T, N, pos, frames

def kip_svg(surf, summit_cx):
    xs, segs, off_x = kip_plan(surf, summit_cx)
    T, N, pos, frames = kip_ticks(segs, off_x)
    kip_svg.info = f"loop {T:.1f}s, {N} ticks"
    sw, sh = kip_sprites.W, kip_sprites.H
    used = sorted({f for f, _ in frames})
    defs = "".join(f'<image id="k-{f}" href="data:image/png;base64,{kip_sprites.FRAMES[f]}" '
                   f'x="{-sw // 2}" y="{-sh}" width="{sw}" height="{sh}" '
                   f'style="image-rendering:crisp-edges;image-rendering:pixelated"/>' for f in used)
    runs = {}                                    # (frame, face) -> list of (start tick, visible)
    cur = None
    for k, fr in enumerate(frames):
        if fr != cur:
            if cur is not None:
                runs.setdefault(cur, []).append((k, 0))
            runs.setdefault(fr, []).append((k, 1))
            cur = fr
    uses = []
    for (f, face), ev in sorted(runs.items()):
        if ev[0][0] != 0:
            ev = [(0, 0)] + ev
        vals = ";".join(str(v) for _, v in ev)
        kts = ";".join(f"{k / N:.5f}".rstrip("0").rstrip(".") if k else "0" for k, _ in ev)
        tf = ' transform="scale(-1 1)"' if face == "L" else ""
        uses.append(f'<use href="#k-{f}"{tf} opacity="0"><animate attributeName="opacity" calcMode="discrete" '
                    f'values="{vals}" keyTimes="{kts}" dur="{T:.3f}s" repeatCount="indefinite"/></use>')
    vals = ";".join(f"{x:g} {y:g}" for x, y in pos)
    return (f'<g opacity="0"><animate attributeName="opacity" from="0" to="1" begin="1.3s" dur="0.4s" fill="freeze"/>'
            f'<defs>{defs}</defs>'
            f'<g><animateTransform attributeName="transform" type="translate" calcMode="discrete" '
            f'values="{vals}" dur="{T:.3f}s" repeatCount="indefinite"/>'
            f'<g transform="scale(.25)">{"".join(uses)}</g></g></g>')


def week_x(week):
    """Horizontal centre of week `week` (0..51) in logical px."""
    return 8 + week * 3.5

def month_ticks(end):
    """[(x, 'JAN')...] for every 1st-of-month inside the 52-week window, aligned to the day's position."""
    start = end - dt.timedelta(days=WEEKS * 7 - 1)
    out, d = [], dt.date(start.year, start.month, 1)
    while d <= end:
        if d >= start:
            age = (end - d).days                       # week w covers ages 7k..7k+6, k = 51 - w, centre 7k+3
            out.append((week_x(WEEKS - 1 - (age - 3) / 7), MONTHS[d.month - 1]))
        d = dt.date(d.year + (d.month == 12), d.month % 12 + 1, 1)
    return out

def render(weeks, total, end=None, fade=PAGE, seed=7, kip=True):
    rng = random.Random(seed)
    sky, peaks, front = Layer(), Layer(), Layer()

    # sky: banded gradient
    for y in range(H):
        t = min(1, y / 42)
        t = round(t * 14) / 14
        c = lerp(SKY_TOP, SKY_LOW, t)
        for x in range(W):
            sky.set(x, y, c)
    # moon with a single soft halo (upper left, like the footer)
    mx, my, r = 20, 10, 4.4
    for y in range(H):
        for x in range(W):
            d = math.hypot(x - mx, y - my)
            if d <= r:
                c = MOON_SH if (x - mx) + (y - my) > 3.2 else MOON
                sky.set(x, y, c)
            elif d <= r + 2.2:
                sky.set(x, y, lerp(sky.px[(x, y)], (180, 200, 235), 0.22))
    sky.set(18, 9, MOON_CR)

    # data peaks
    GROUND_Y = 46
    mx_week = max(weeks) if weeks else 0
    ref = max(mx_week, 14)
    peak_list = []
    summit_cx = None
    order = sorted((c for c in weeks if c > 0), reverse=True)
    dome_min = order[0] if order and order[0] >= 6 else 10**9     # busiest week becomes Half Dome
    for i, c in enumerate(weeks):
        if c <= 0:
            continue
        h = 5 + 24 * (c / ref) ** 0.75 + rng.uniform(-1.0, 1.0)
        cx = week_x(i)                          # 52 weeks span x=8..187; right margin clears the fade
        sl = 1.5 + rng.random() * 0.9
        sr = 2.0 + rng.random() * 1.2
        dome = c >= dome_min and h >= 16
        if dome:
            dome_min = 10**9                    # only one dome
            summit_cx = cx
        peak_list.append((cx, h, sl, sr, dome))
    top = [None] * W
    owner = [None] * W
    for x in range(W):
        best = -1
        for p in peak_list:
            cx, h, sl, sr, dome = p
            dx = x - cx
            if dome:   # Half Dome: rounded back, sheer face
                v = h - (dx * dx) / (h * 0.4) if dx >= 0 else h + dx * 3.4   # sheer face west, like the real one
            else:
                v = h - (-dx * sl if dx < 0 else dx * sr)
            if v > best:
                best, owner[x] = v, p
        if best > 0:
            top[x] = int(round(GROUND_Y - best))
    for x in range(W):
        if top[x] is None:
            continue
        cx, h, sl, sr, dome = owner[x]
        lit = x <= cx
        snow_depth = 0 if h < 16 else 1 + int((h - 16) // 8)
        for y in range(top[x], H):
            d = y - top[x]
            if d == 0:
                c = SNOW_L if (snow_depth and lit) else SNOW_R if snow_depth else ROCK_RIM_L if lit else ROCK_RIM_R
            elif d <= snow_depth:
                c = SNOW_L if lit else SNOW_R
            else:
                c = ROCK_L if lit else ROCK_R
            peaks.set(x, y, c)

    # front: a single gentle hill line, a few small pine clusters, ground
    ph = rng.uniform(0, 6)
    hill_top = [int(47 - (1.0 + 1.15 * math.sin(x / 14.0 + ph))) for x in range(W)]
    for x in range(W):
        front.set(x, hill_top[x], HILL_RIM)
        for y in range(hill_top[x] + 1, H):
            front.set(x, y, HILL if y < hill_top[x] + 3 else HILL_D)
    # three small pine clusters (left, mid, mid-right), kept clear of a far-right dome
    def pine(x, hgt):
        base = hill_top[min(W - 1, max(0, x))] + 1
        for k in range(hgt):
            half = 0 if k < 2 else (1 if k < hgt - 1 else 1)
            y = base - hgt + k
            for dx in range(-half, half + 1):
                front.set(x + dx, y, PINE_L if dx < 0 else PINE)
        front.set(x, base, (20, 32, 50))
    pine(30, 5); pine(35, 4)
    pine(86, 5); pine(91, 4); pine(96, 5)
    pine(140, 4); pine(145, 5)
    for x in range(W):
        for y in range(51, H):
            front.set(x, y, GROUND)

    # walkable surface for Kip: whichever of peak / hill is higher in each column
    surf = [min(top[x] if top[x] is not None else 99, hill_top[x]) for x in range(W)]
    if summit_cx is None and peak_list:           # no dome: summit the tallest real peak
        tallest = max(peak_list, key=lambda p: p[1])
        if GROUND_Y - tallest[1] < min(hill_top) - 3:
            summit_cx = tallest[0]

    # a handful of stars, kept out of the moon, label and peaks
    stars = []
    for _ in range(200):
        sx, sy = rng.randrange(W), rng.randrange(2, 26)
        if math.hypot(sx - mx, sy - my) < r + 6 or (sx > W - 90 and sy < 10):
            continue
        if top[sx] is not None and sy >= top[sx] - 1:
            continue
        if any(abs(sx - a) < 10 and abs(sy - b) < 6 for a, b, _ in stars):
            continue
        stars.append((sx, sy, rng.choice(STAR)))
        if len(stars) >= 9:
            break

    # assemble svg
    hexc = lambda c: f"#{c[0]:02x}{c[1]:02x}{c[2]:02x}"
    star_static, star_tw = [], []
    for i, (sx, sy, c) in enumerate(stars):
        if i % 4 == 0:   # two or three twinkle, gently
            dur = 2.8 + (i % 5) * 0.6
            star_tw.append(f'<rect x="{sx}" y="{sy}" width="1" height="1" fill="{hexc(c)}">'
                           f'<animate attributeName="opacity" values="1;0.45;1" dur="{dur:.1f}s" begin="-{(i % 7) * 0.5:.1f}s" repeatCount="indefinite"/></rect>')
        else:
            star_static.append(f'<rect x="{sx}" y="{sy}" width="1" height="1" fill="{hexc(c)}"/>')

    label = f"{total} CONTRIBUTION{'S' if total != 1 else ''} IN THE LAST YEAR"
    wlab = text_width(label)
    lr, _ = text_rects(label, W - 8 - wlab, 4.5, ACCENT)
    # month axis: a tick at each 1st of the month and its abbreviation, on the dark band below the hills
    end = end or dt.date.today()
    last_right = -99
    for x, name in month_ticks(end):
        wm = text_width(name, 0.75)
        if x < 12 or x + wm > W - 12 or x < last_right + 3:
            continue
        lr.append((round(x - 0.5), 53, 1, 1.5, TICK))
        r, _ = text_rects(name, x - 0.5, 55.4, AXIS, px=0.75)
        lr += r
        last_right = x + wm
    by_col = {}
    for x, y, w, h, c in lr:                    # one compact path per colour
        by_col.setdefault(c, []).append(f"M{x:g} {y:g}h{w:g}v{h:g}h-{w:g}z")
    label_svg = "".join(f'<path fill="{hexc(c)}" d="{"".join(d)}"/>' for c, d in by_col.items())

    f = hexc(fade)
    defs = f"""<defs>
<linearGradient id="ft" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{f}"/><stop offset="1" stop-color="{f}" stop-opacity="0"/></linearGradient>
<linearGradient id="fb" x1="0" y1="1" x2="0" y2="0"><stop offset="0" stop-color="{f}"/><stop offset="1" stop-color="{f}" stop-opacity="0"/></linearGradient>
<linearGradient id="fl" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="{f}"/><stop offset="1" stop-color="{f}" stop-opacity="0"/></linearGradient>
<linearGradient id="fr" x1="1" y1="0" x2="0" y2="0"><stop offset="0" stop-color="{f}"/><stop offset="1" stop-color="{f}" stop-opacity="0"/></linearGradient>
<clipPath id="cv"><rect width="{W}" height="{H}"/></clipPath></defs>"""
    rise = ('<animateTransform attributeName="transform" type="translate" values="0 24;0 0" dur="1.2s" '
            'calcMode="spline" keySplines="0.2 0.7 0.3 1" keyTimes="0;1" fill="freeze"/>')
    fades = (f'<g shape-rendering="auto"><rect width="{W}" height="10" fill="url(#ft)"/>'
             f'<rect y="{H - 8}" width="{W}" height="8" fill="url(#fb)"/>'
             f'<rect width="11" height="{H}" fill="url(#fl)"/><rect x="{W - 11}" width="11" height="{H}" fill="url(#fr)"/></g>')
    title = f"Contribution mountains: {total} contributions in the last year, one peak per week, labelled by month."
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W * S}" height="{H * S}" '
           f'shape-rendering="crispEdges" role="img" aria-label="{title}"><title>{title}</title>{defs}'
           f'<g clip-path="url(#cv)">'
           + sky.svg() + "<g>" + "".join(star_static) + "".join(star_tw) + "</g>"
           + "<g>" + rise + peaks.svg()[3:-4] + "</g>"   # peaks rise in once on load
           + front.svg()
           + (kip_svg(surf, summit_cx) if kip and kip_sprites else "")
           + fades + label_svg + "</g></svg>")
    return svg


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--user", default=os.environ.get("GITHUB_REPOSITORY_OWNER", "camoleary17"))
    ap.add_argument("--out", required=True)
    ap.add_argument("--json")
    ap.add_argument("--simulate", choices=["busy", "empty"])
    ap.add_argument("--fade", default="0d1117", help="edge fade colour (page background)")
    ap.add_argument("--no-kip", action="store_true", help="leave the goat out")
    a = ap.parse_args()
    if a.json:
        days = json.load(open(a.json))
    elif a.simulate == "busy":
        days = simulate_busy()
    elif a.simulate == "empty":
        days = [{"date": (dt.date.today() - dt.timedelta(days=i)).isoformat(), "count": 0} for i in range(365)]
    elif os.environ.get("GITHUB_TOKEN"):
        try:
            days = fetch_graphql(a.user, os.environ["GITHUB_TOKEN"])
        except (Exception, SystemExit) as e:  # fall back to the public calendar
            print(f"GraphQL failed ({e}); using public contributions page", file=sys.stderr)
            days = fetch_public(a.user)
    else:
        days = fetch_public(a.user)
    weeks, total, end = weekly(days)
    fade = tuple(int(a.fade.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
    svg = render(weeks, total, end=end, fade=fade, kip=not a.no_kip)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    open(a.out, "w").write(svg)
    print(f"wrote {a.out}: {total} contributions, {sum(1 for w in weeks if w)} active weeks, {len(svg)//1024} KB")

if __name__ == "__main__":
    main()
