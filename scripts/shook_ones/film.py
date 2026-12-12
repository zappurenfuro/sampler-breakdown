from mix import *
import math
from functools import lru_cache
from PIL import Image

import skia as sk

W, H = 1080, 1350
tempo = f"{cfg['bpm']:g} BPM"
black = "#101111"
white = "#F5F3E9"
dim = "#A7ACA9"
iron = "#313436"
ivory = "#D8D6CE"
ink = "#171819"
tang = "#FF6337"
palette = ["#FFE16A", "#FF7950", "#89BCFF"]
col = dict(zip("ABC", palette))
top = 785
L, R = 100, 980
D = R - L


def clamp(t):
    return max(0.0, min(t, 1.0))


def sm(t):
    t = clamp(t)
    return t * t * t * (10 + t * (6 * t - 15))


def blend(a, b, t):
    return a + (b - a) * t


@lru_cache(None)
def color(c):
    return int("FF" + c[1:], 16)


def mixc(a, b, z):
    return "#" + "".join(
        "%02X" % round(blend(int(a[i : i + 2], 16), int(b[i : i + 2], 16), z))
        for i in (1, 3, 5)
    )


@lru_cache(None)
def paint(c):
    return sk.Paint(Color=color(c), AntiAlias=True)


def box(x, y, w, h):
    return sk.Rect.MakeXYWH(x, y, w, h)


def rec(x, y, w, h, c, r=0):
    p = paint(c) if type(c) == str else c
    if r:
        cv.drawRoundRect(box(x, y, w, h), r, r, p)
    else:
        cv.drawRect(box(x, y, w, h), p)


def dot(x, y, r, c):
    cv.drawCircle(x, y, r, paint(c) if type(c) == str else c)


def line(x, y, X, Y, c=white, w=2):
    cv.drawLine(x, y, X, Y, sk.Paint(Color=color(c), AntiAlias=True, StrokeWidth=w))


def grad(x, y, X, Y, cols, stops=None):
    return sk.Paint(
        Shader=sk.GradientShader.MakeLinear(
            [(x, y), (X, Y)], [color(t) for t in cols], stops
        ),
        AntiAlias=True,
    )


def shadow(x, y, w, h, r, blur, alpha=90, c="#000000"):
    a = sk.Paint(Color=color(c), AntiAlias=True, Alphaf=alpha / 255)
    a.setMaskFilter(sk.MaskFilter.MakeBlur(sk.BlurStyle.kNormal_BlurStyle, blur))
    rec(x, y, w, h, a, r)


def clip(x, y, w, h):
    cv.save()
    cv.clipRect(box(x, y, w, h), doAntiAlias=True)


def stroke(x, y, w, h, c, r=0, s=2):
    rec(
        x,
        y,
        w,
        h,
        sk.Paint(
            Style=sk.Paint.kStroke_Style, Color=color(c), StrokeWidth=s, AntiAlias=True
        ),
        r,
    )


def place(im, x, y, w=None, h=None, alpha=1):
    if w is None:
        cv.drawImage(im, x, y)
        return
    cv.drawImageRect(
        im,
        box(x, y, w, h or w),
        sk.SamplingOptions(sk.FilterMode.kLinear),
        sk.Paint(Alphaf=clamp(alpha), AntiAlias=True),
    )


fonts = {
    a: sk.Typeface.MakeFromFile(str(k) + ".ttf")
    for a, k in [("m", "mono"), ("b", "G700"), ("r", "G520")]
}


@lru_cache(None)
def font(size, wt):
    f = sk.Font(fonts[wt], size)
    f.setSubpixel(True)
    f.setLinearMetrics(True)
    f.setEdging(sk.Font.kAntiAlias)
    f.setHinting(sk.FontHinting.kNone)
    return f


def txt(s, x, y, size, c=white, wt="b", a="l", limit=0):
    f = font(size, wt)
    w = f.measureText(s)
    if limit and w > limit:
        return txt(s, x, y, int(size * limit / w), c, wt, a)
    x -= w * dict(l=0, r=1, c=0.5)[a]
    cv.drawString(s, x, y, f, paint(c))
    return w


def meter(s, x, y, size=34, c=dim, a="r"):
    return txt(s, x, y, size, c, "m", a)


def stamp(w, h, f, noise=0):
    global cv
    old = cv
    surf = sk.Surface(w, h)
    cv = surf.getCanvas()
    cv.clear(0)
    f()
    im = surf.makeImageSnapshot()
    cv = old
    if noise:
        a = im.toarray(colorType=sk.ColorType.kRGBA_8888_ColorType)
        n = np.random.default_rng(155).normal(0, noise, (h, w, 1))
        a[:, :, :3] = np.clip(a[:, :, :3].astype(float) + n, 0, 255)
        im = sk.Image.fromarray(a, colorType=sk.ColorType.kRGBA_8888_ColorType)
    target = sk.Surface(w, h)
    target.getCanvas().clear(0)
    target.getCanvas().drawImage(im, 0, 0)
    return target.makeImageSnapshot()


cv = None
art = [sk.Image.open("cover" + j + ".png") for j in "0123"]


def read(k):
    return sf.read(k + ".wav", dtype="float32")[0].mean(axis=1)


bus = {
    k: read(k if k == "mix" else "stem_" + k)
    for k in ["mix", "Piano", "Bass", "Kick", "Snare", "Hat", "Strings"]
}
for k in ["A", "B", "C", "Kick", "Snare", "Hat", "Strings"]:
    bus["pad" + k] = read("../Sampler/" + k)
for k in "ABC":
    bus[k] = bus["pad" + k]
bus["raw"] = read("jessica")[
    sec(cfg["piano_start"]) : sec(cfg["piano_start"]) + round(b(4) * rates[0])
]
bus["source"] = read("jessica")


def pathof(points):
    path = sk.Path()
    path.addPoly(points, True)
    return path


@lru_cache(1024)
def envelope(k, o, n, N):
    a = bus[k]
    z = a if n == 0 else a[b(o) : b(o + n)]
    marks = np.linspace(0, len(z), N + 1).astype(int)
    rms = np.sqrt(np.add.reduceat(z * z, marks[:-1]) / np.diff(marks))
    peaks = np.maximum.reduceat(abs(z), marks[:-1])
    amp = 0.52 * rms + 0.48 * peaks
    amp = np.minimum(1, amp / max(1e-4, np.quantile(amp, 0.994))) ** 0.88
    pts = [(float(i / N), float(-v)) for i, v in enumerate(amp)]
    return pathof(pts + [(i, -v) for i, v in pts[::-1]])


def wave(x, y, w, h, k, c, o=0, n=0, res=0):
    path = envelope(k, o, n, res or max(36, round(w)))
    cv.save()
    cv.translate(x, y)
    cv.scale(w, h * 0.5)
    cv.drawPath(path, paint(c))
    cv.restore()


def pointer(x, y, h, c=white):
    rec(x - 2, y, 4, h, c)
    cv.drawPath(
        pathof(
            [
                (x - 10, y - 9),
                (x + 10, y - 9),
                (x + 10, y - 4),
                (x, y + 7),
                (x - 10, y - 4),
            ]
        ),
        paint(c),
    )


def screw(x, y, angle):
    cv.save()
    cv.translate(x, y)
    dot(0, 1, 16, "#F4F1E9")
    dot(0, -0.4, 15.5, "#84827B")
    dot(0, 0, 14, "#545450")
    dot(0, 0, 12.5, grad(-6, -10, 6, 11, ["#868582", "#F3F3EB", "#A3A39F", "#D7D7CE"]))
    cv.rotate(angle)
    rec(-8.5, -1.4, 17, 4, "#EAE7DE", 1.7)
    rec(-8.5, -2.4, 17, 3.6, "#353632", 1.7)
    cv.restore()


def cabinet():
    rec(0, 0, 1080, 2200, grad(10, 0, 1100, 2200, ["#EFEEE7", "#DAD8CF", "#C2BEB5"]))
    for y in [44, top + 1300]:
        screw(46, y, 29)
        screw(1034, y, -47)
    cv.save()
    cv.translate(0, top)
    rec(45, 39, 990, 865, "#FAF9F1", 50)
    rec(45, 33, 990, 866, grad(0, 33, 0, 899, ["#85847E", "#ACABA4", "#FAF9F1"]), 50)
    rec(48, 37, 984, 858, "#151615", 47)
    rec(
        50,
        40,
        980,
        852,
        grad(100, 40, 870, 900, ["#474945", "#232425", "#171818", "#343433"]),
        45,
    )
    rec(54, 46, 972, 842, "#101110", 42)
    stroke(55, 47, 970, 840, "#080908", 42, 3)
    rec(
        58,
        50,
        964,
        833,
        grad(70, 52, 780, 880, ["#202323", "#151719", "#111314", "#101213"]),
        38,
    )
    # Vent slots and the three pad wells.
    for i in range(34):
        x = 204 + 20 * i
        rec(x, 1297, 10, 27, "#E6E4DA", 5)
        rec(x, 1295, 10, 27, "#75736F", 5)
        rec(x + 1, 1295, 8, 25, "#3F3F3C", 4)
    for j in range(3):
        x = 60 + j * 328
        shadow(x + 4, 972, 300, 283, 38, 13, 97)
        rec(x - 4, 959, 312, 292, "#FAF8F1", 36)
        rec(x - 4, 954, 312, 294, "#918E86", 36)
        rec(x - 2, 957, 308, 289, "#111212", 34)
    cv.restore()


board = stamp(W, top + H, cabinet, 2.4)


def keycap(j, active, kit):
    k = "ABC"[j]
    accent = palette[j]
    c = black if active else white
    face = (
        [mixc(accent, "#FFFCDE", 0.24), accent, mixc(accent, ink, 0.05)]
        if active
        else ["#424444", "#343636", "#262829"]
    )
    rec(0, 2, 294, 276, grad(0, 0, 0, 278, ["#565859", "#171818", "#070808"]), 29)
    rec(1, 0, 292, 262, grad(0, 0, 0, 262, ["#797B79", "#474846", "#121313"]), 28)
    rec(3, 4, 288, 253, grad(32, 3, 116, 259, face), 26)
    rec(23, 25, 248, 12, black if active else "#1A1B1C", 6)
    rec(25, 26, 244, 8, ink if active else (accent if kit != 2 else "#535655"), 4)
    if kit == 2:
        txt("ABC"[j], 24, 146, 106, "#848586")
        return
    if kit:
        names = {
            1: ["Kick", "Snare", "Hat"],
            3: ["Strings", "Snare", "Hat"],
            4: ["Piano", "Bass", "Drums"],
        }
        label = names[kit][j]
        txt("Hi-hat" if label == "Hat" else label, 25, 131, 64, c, limit=245)
        key = ["A", "C", "padSnare"][j] if kit == 4 else "pad" + label
        wave(29, 199, 234, 56, key, c if active else accent, res=228)
    else:
        txt(k, 24, 146, 106, c)
        txt(["Piano", "Piano", "Bass"][j], 263, 138, 38, c, "r", "r")
        wave(28, 203, 238, 56, k, c if active else accent, res=232)


caps = {
    (j, a, d): stamp(294, 280, lambda: keycap(j, a, d), 1.7)
    for j in range(3)
    for a in range(2)
    for d in range(5)
}


def pads(pressure, kit=False):
    for j, t in enumerate(pressure):
        x = 65 + 328 * j
        t = clamp(t)
        y = 961 + 6 * t
        place(caps[j, 0, kit], x, y, 294, 280 - 7 * t)
        if t > 0.01:
            place(
                caps[j, 1, kit],
                x,
                y,
                294,
                280 - 7 * t,
                0.78 + 0.22 * t if t >= 0.43 else t * 0.38,
            )


def vinyl():
    y, x = np.mgrid[-512:512, -512:512] / 512.0
    r = np.hypot(x, y)
    ang = np.arctan2(y, x)
    glint = 0.5 + 0.5 * np.cos(ang * 2 + 1.93)
    grain = np.random.default_rng(1).normal(0, 1.3, r.shape)
    f = 12 + grain + 6 * np.cos(ang * 4 - 0.4) + glint**4 * 19 + glint**24 * 33
    f += (
        (4 + glint**12 * 14) * np.sin(r * 890 + 2 * np.sin(r * 69))
        + (np.cos(r * 57) > 0.973) * 11
        + 5 * np.sin(r * 279)
    )
    f[r > 0.952] = 8 + 48 * (glint[r > 0.952] ** 8)
    f[r > 0.972] += 10
    f[r > 0.98] -= 9
    f[r > 0.994] += 41
    pix = (
        np.stack([f, f + 1, f + 3, 255 * np.clip((1 - r) * 512, 0, 1)], 2)
        .clip(0, 255)
        .astype("uint8")
    )
    return sk.Image.fromarray(pix, colorType=sk.ColorType.kRGBA_8888_ColorType)


disc = vinyl()


def cover(j):
    place(art[j], 0, 0, 500)
    rec(0, 0, 4, 500, "#252525")
    rec(4, 0, 2, 500, "#656565")
    rec(6, 0, 494, 2, "#555754")
    stroke(1, 1, 498, 498, "#1B1B1B", 0, 1)


sleeves = [stamp(500, 500, lambda: cover(i), 1.6) for i in range(4)]


def spin(j, t, cx, cy, d, op):
    w = d
    dx = cx + op * w * 0.49
    x = cx - w * 0.5 - op * w * 0.50
    y = cy - w * 0.5
    cv.save()
    shadow(dx - w * 0.48, cy - w * 0.45, w * 0.96, w * 0.97, w * 0.5, 16, 103)
    shadow(dx - w * 0.492, cy - w * 0.479, w * 0.984, w * 0.985, w * 0.5, 5, 121)
    place(disc, dx - w * 0.49, cy - w * 0.49, w * 0.98)
    cv.save()
    cv.translate(dx, cy)
    cv.rotate(200 * t)
    dot(0, 0, w * 0.173, "#343435")
    dot(0, 0, w * 0.166, "#090A0B")
    cv.save()
    cv.clipPath(sk.Path().addCircle(0, 0, w * 0.159), doAntiAlias=True)
    place(art[j], -w * 0.159, -w * 0.159, w * 0.318)
    cv.restore()
    dot(0, 0, w * 0.012, ivory)
    dot(0, 1, w * 0.009, "#77746D")
    cv.restore()
    cv.translate(x + w / 2, y + w / 2)
    cv.rotate(-5.5 + op * 3)
    shadow(-w * 0.485 + 4, -w * 0.485 + 24, w * 0.97, w * 0.98, 0, 22, 107)
    shadow(-w * 0.5 + 5, -w * 0.5 + 8, w, w, 0, 7, 130)
    place(sleeves[j], -w / 2, -w / 2, w)
    cv.restore()


def ruler(x, y, w, n, major=4):
    for j in range(n + 1):
        h = 20 if j % major == 0 else 9
        rec(x + w * j / n - 1, y - h, 2, h, "#757B79" if h > 10 else "#484D4B")


def sampleblock(k, x, y, w, h, ratio=1, lit=False, letter=False):
    c = col[k]
    fill = c if lit else mixc("#111315", c, 0.18)
    rec(x, y, w, h, fill, 6)
    if not lit:
        stroke(x + 1, y + 1, w - 2, h - 2, mixc(black, c, 0.76), 5, 2)
    wc = ink if lit else c
    pad = 8 if w > 80 else 3
    clip(x + pad, y, w - 2 * pad, h)
    wave(
        x + pad,
        y + h * 0.5 + (17 if letter else 0),
        (w - 2 * pad) / ratio,
        h * 0.5 if letter else h * 0.77,
        k,
        wc,
        res=384 if h >= 150 else 215,
    )
    cv.restore()
    if letter:
        txt(k, x + 12, y + 39, 36, wc)


def review(times, path="decktest"):
    s = Image.new("RGB", (4 * 324, 405 * math.ceil(len(times) / 4)), "#464646")
    for i, t in enumerate(times):
        im = frame(t * B)
        pic = Image.fromarray(im.toarray(colorType=sk.ColorType.kRGBA_8888_ColorType))
        s.paste(
            pic.resize((324, 405), Image.Resampling.LANCZOS),
            (324 * (i % 4), 405 * (i // 4)),
        )
    s.save(path + ".jpg", quality=94)


fps = 30
records = [
    ("Shook Ones, Pt. II", "Mobb Deep"),
    ("Jessica", "Herbie Hancock"),
    ("Dirty Feet", "Daly-Wilson Big Band"),
    ("Kitty with the Bent Frame", "Quincy Jones"),
]
padNames = ["Kick", "Snare", "Hat"]


def heading(s, r="", c=dim):
    txt(s, L, 153, 55, white, limit=560 if r else 860)
    if r:
        txt(r, R, 149, 35, c, "m", "r", limit=302)


def playwave(k, x, y, w, h, frac, c=white, off=0, d=0, head=True):
    z = clamp(frac)
    rec(x, y - 1, w, 2, "#383C3E")
    wave(x, y, w, h, k, mixc(black, c, 0.4), off, d, res=750)
    if z > 0:
        clip(x, y - h, z * w, h * 2)
        wave(x, y, w, h, k, c, off, d, res=750)
        cv.restore()
    if head and 0 <= frac < 1:
        pointer(x + z * w, y - h * 0.55, h * 1.10)


def press(t, d):
    return (
        0
        if t < 0 or t >= d
        else 1 - 0.17 * sm(t / 0.47) - 0.75 * sm((t - d + 0.22) / 0.22)
    )


def pulse(t, times):
    return max([0] + [1 - sm((t - p) / 0.48) for p in times if p <= t])


def ruler4(y, x=L, w=D, beats=4):
    for i in range(beats):
        meter(str(1 + i % 4), x + i * w / beats, y, 33, dim, "l")


def card(j, u):
    title, artist = records[j]
    txt(title, 91, 125, 91, ink, limit=904)
    txt(artist, 94, 194, 51, "#52514D", "r", limit=595)
    meter(["94 BPM", "0:00–0:05"][j], 985, 190, 33, "#464541")
    spin(j, u * B, 540, 503, 475, 0.48 + 0.395 * sm(u * B / 1.15))


def sourcegraph(u, y, h, inside=False, mark=0, which=0, label=True):
    off = cfg["piano_start"] / (8 * B)
    length = rates[0] / 2
    x = L + D * off
    w = D * length
    wave(L, y, D, h, "source", "#737779", 0, 8)
    width = w * rates[which] / rates[0]
    clip(x - 2, y - h, width + 4, h * 2)
    rec(x, y - h * 0.55, w, h * 1.1, "#393321" if which == 0 else "#48281D")
    wave(x, y, w, h, "raw", palette[which])
    cv.restore()
    for xx in [x, x + width]:
        line(xx, y - h * 0.55, xx, y + h * 0.55, palette[which], 3)
    ruler(L, y + h / 2 + 49, D, 32)
    if inside:
        if mark >= 0:
            pointer(x + w * clamp(mark), y - h * 0.55 - 6, h * 1.1 + 12)
    else:
        pointer(L + D * u / 8, y - h * 0.56, h * 1.12)
        if not label:
            return x, w
        txt(
            "%.2f s" % (rates[0] * 4 * B),
            x + w / 2,
            y + h / 2 + 108,
            41,
            palette[0],
            "m",
            "c",
        )
    return x, w


def intro(beat):
    j = int(beat >= 4)
    u = beat - j * 4
    move = sm((beat - 10.45) / 1.22)
    cv.save()
    cv.translate(0, -top * move)
    place(board, 0, 0)
    if move < 1:
        card(j, u)
    cv.translate(0, top)
    txt("Piano sample" if j else "Original instrumental", L, 143, 46)
    meter("%.2f s" % (u * B), R, 141, 35, dim)
    y = 310 - move * 55
    h = 202 - move * 72
    if j:
        x, w = sourcegraph(u, y, h, label=not move)
        if move:
            for n in range(3):
                v = sm((beat - 10.8 - 0.12 * n) / 0.98)
                place(caps[n, 0, 2 if v < 0.96 or n == 2 else 0], 65 + n * 328, 961)
                if n < 2 and 0 < v < 0.97:
                    sampleblock(
                        "AB"[n],
                        blend(x, 67 + n * 328, v),
                        blend(y - h / 2, 971, v),
                        blend(w, 286, v),
                        blend(h, 235, v),
                        lit=True,
                        letter=True,
                    )
    else:
        playwave("mix", L, y, D, h, u / 4, off=0, d=4)
        ruler(L, y + h / 2 + 43, D, 32)
        ruler4(512, beats=4)
    cv.restore()


def piano(name, u):
    ix = int(name == "B")
    k = "AB"[ix]
    c = palette[ix]
    heading("Jessica", "Speed")
    x, w = sourcegraph(0, 257, 143, True, u / 4 * rates[ix] / rates[0], ix)
    width = D * blend(rates[0] if ix == 0 else 1, 1, sm(u / 0.55))
    right = x + w * rates[ix] / rates[0]
    path = (
        sk.Path()
        .moveTo(x, 336)
        .cubicTo(x, 413, L, 391, L, 477)
        .lineTo(L + width, 477)
        .cubicTo(L + width, 391, right, 413, right, 336)
        .close()
    )
    cv.drawPath(
        path,
        grad(0, 336, 0, 477, [mixc("#151719", c, 0.035), mixc("#151719", c, 0.25)]),
    )
    playwave("mix", L, 574, width, 171, u / 4, c, 12 + 4 * ix, 4)
    txt("Pad " + k, L, 795, 64, c)
    meter("%d%%" % round(100 * rates[ix]), R, 799, 72, white)
    pads([press(u, 4) if ix == i else 0 for i in range(3)])
    place(caps[2, 0, 2], 721, 961)


def makebass(u):
    heading("One piano note", "Bass", palette[2])
    for i, (text, o, d) in enumerate(
        [("Piano", 20, 0.492), ("Pitched down", 21, 1), ("Bass", 22, 1.84)]
    ):
        y = 263 + i * 212
        t = u - o + 20
        c = palette[0] if i == 0 else palette[2]
        txt(text, L, y, 41, c if 0 <= t < d else dim, "r")
        meter(
            ["311 Hz", "46 Hz", "Filtered"][i], R, y, 32, white if 0 <= t < d else dim
        )
        playwave("mix", L, y + 81, D, 111, t / d, c, o, d)
    pads([0, 0, press(u - 1, 1) + press(u - 2, 1.84)])


def sample_record(j, o, d, u):
    name, artist = records[j]
    cv.save()
    cv.translate(0, 0)
    place(art[j], L, 105, 216)
    if j == 2:
        txt("Dirty Feet", 354, 198, 72)
        txt(artist, 355, 275, 46, dim, "r", limit=610)
    else:
        txt("Kitty with the", 354, 171, 59)
        txt("Bent Frame", 354, 232, 59)
        txt(artist, 355, 298, 43, dim, "r")
    cv.restore()
    txt("Drum break" if j == 2 else "Strings", L, 440, 49)
    meter("%.2f s" % (u * B), R, 439, 33, dim)
    playwave("mix", L, 593, D, 191, u / d, off=o, d=d)
    ruler(L, 747, D, 32)
    if j == 2:
        taps = []
        for i, (t, lab) in enumerate(
            [(0.575, "Kick"), (1.143, "Snare"), (1.436, "Hi-hat")]
        ):
            x = L + D * t / (B * d)
            line(x, 482, x, 704, palette[i], 4)
            hit = 0 <= u * B - t < 0.28
            txt(lab, x + [0, -23, 25][i], 819, 34, palette[i], "b", "c")
            taps.append(1.0 if hit else 0)
        pads(taps, 1)
    else:
        x = L + cfg["string_start"] * D / (B * d)
        line(x, 477, x, 708, palette[0], 4)
        meter("1:16", x, 817, 34, palette[0], "c")
        pads([press(u - cfg["string_start"] / B, 4), 0, 0], 3)


def instrument_rows(group, x, y, h, o, d, v, colors=None):
    w = R - x
    for i in range(d + 1):
        z = x + w * i / d
        line(z, y, z, y + h * len(group), "#4A4D4E" if i % 4 == 0 else "#303334", 2)
    for j, key in enumerate(group):
        c = colors[j] if colors else white
        yy = y + h * (j + 0.5)
        txt("Hi-hat" if key == "Hat" else key, L, yy + 13, 37, c, "r", limit=x - L - 18)
        playwave(key, x, yy, w, h * 0.78, v / d, c, o, d, False)
    pointer(x + w * v / d, y - 6, len(group) * h + 14)


def drum_screen(name, o, u):
    hook = name == "hook"
    heading(
        "Strings + drums" if hook else "Dirty Feet", tempo if hook else "Drum chops"
    )
    times = [[0] if hook else kickpat, snarepat, hatpat]
    names = ["Strings" if hook else "Kick", "Snare", "Hat"]
    ruler4(249)
    for j in range(3):
        y = 274 + j * 59
        for i in range(8):
            x = L + i * D / 8
            t = i * 0.5
            on = t in times[j] or (hook and not j)
            c = palette[j]
            rec(
                x + 2,
                y,
                D / 8 - 5,
                47,
                (c if t <= u < t + 0.5 else mixc(black, c, 0.58)) if on else "#2C3031",
                5,
            )
    pointer(L + D * u / 4, 267, 184)
    instrument_rows(names, 274, 491, 111, o, 4, u, palette)
    pressure = [pulse(u, z) for z in times]
    if hook:
        pressure[0] = press(u, 4)
    pads(pressure, 3 if hook else 1)


def finale(o, u):
    place(art[0], L, 100, 150)
    txt("Shook Ones, Pt. II", 284, 169, 67, limit=693)
    txt("Mobb Deep", 285, 233, 44, dim, "r")
    meter("Rebuilt", R, 231, 32, dim)
    phase = int(u // 4)
    v = u % 4
    group = ["Piano", "Bass", "Kick", "Snare", "Hat"]
    if o == 40:
        group += ["Strings"]
    x = 266
    ruler4(323, x, R - x)
    instrument_rows(
        group,
        x,
        352,
        474 / len(group),
        o + 4 * phase,
        4,
        v,
        [palette[phase % 2], palette[2], white, white, white, "#CCB1F9"],
    )
    pads([press(u, 4), press(u - 4, 4), max(press(u - t, d) for t, n, d in basspat)])


def original(u):
    # Return to the opening sleeve. The cursor traverses all four bars once.
    place(board, 0, 0)
    card(0, u)
    cv.save()
    cv.translate(0, top)
    txt("Original instrumental", L, 143, 46, white)
    meter("%.2f s" % (u * B), R, 141, 35, dim)
    playwave("mix", L, 310, D, 202, u / 16, palette[0], 56, 16)
    ruler(L, 454, D, 64, 4)
    for i in range(4):
        meter(
            str(i + 1), L + D * i / 4, 514, 34, white if int(u / 4) == i else dim, "l"
        )
    cv.restore()


def frame(t, tagged=True):
    global cv
    surf = sk.Surface(W, H)
    cv = surf.getCanvas()
    beat = t / B
    o = 0
    for name, d in scenes:
        if beat < o + d:
            break
        o += d
    u = beat - o
    if beat < 12:
        intro(beat)
    elif name == "end":
        if tagged and u >= 6.25:
            z = sm((u - 6.25) / 1.95)
            if z < 1:
                cv.save()
                cv.translate(W / 2, H / 2)
                cv.scale(1 + 0.89 * z, 1 + 0.89 * z)
                cv.translate(-W / 2, -H / 2 - 565 * z)
                original(u)
                rec(
                    58,
                    top + 50,
                    964,
                    833,
                    sk.Paint(
                        Color=color("#101213"),
                        Alphaf=sm((u - 6.4) / 1.58),
                        AntiAlias=True,
                    ),
                    38,
                )
                cv.restore()
            else:
                cv.clear(color("#101213"))
            opacity = sm((u - 8.05) / 0.97) * (1 - sm((u - 15.02) / 0.95))
            if opacity > 0:
                txt(
                    cfg["credit"],
                    W / 2,
                    698,
                    84,
                    mixc("#101213", white, opacity),
                    "r",
                    "c",
                    890,
                )
        else:
            original(u)
            if u > 12.5:
                rec(
                    0,
                    0,
                    W,
                    H,
                    sk.Paint(Color=color("#101213"), Alphaf=sm((u - 12.5) / 3.38)),
                )
    else:
        place(board, 0, -top)
        if name in ("A", "B"):
            piano(name, u)
        elif name == "filter":
            makebass(u)
        elif name in ("break", "strings"):
            sample_record(2 if name == "break" else 3, o, d, u)
        elif name in ("kit", "hook"):
            drum_screen(name, o, u)
        else:
            finale(o, u)
    return surf.makeImageSnapshot()


if __name__ == "__main__":
    review(
        [
            1.6,
            9,
            11.3,
            13,
            17,
            22.3,
            26.7,
            29.4,
            34.5,
            37.2,
            42,
            47.3,
            50.2,
            57.3,
            63.3,
            68,
        ],
        "proof",
    )
