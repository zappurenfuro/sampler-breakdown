from mix import *
import sys, math, subprocess
from functools import lru_cache
from PIL import Image

import skia as sk

W, H = 1080, 1350
tempo = f"{settings['bpm']:g} BPM"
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
    return im


cv = None
art = [sk.Image.open("cover" + j + ".png") for j in "ab"]


def read(k):
    return sf.read(k + ".wav", dtype="float32")[0].mean(axis=1)


bus = {k: read(k) for k in ["mix", "Kick", "Clap", "Hi-hat", "Horns", "Bass"]}
for k in "ABC":
    off = 8 + (cuts[k] - start) / B
    bus[k] = bus["mix"][b(off) : b(off + ln[k] * speed)]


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
        name = ["Kick", "Clap", "Hi-hat"][j]
        txt(name, 25, 131, 67, c, limit=249)
        wave(
            29,
            199,
            234,
            56,
            name,
            c if active else accent,
            [78, 81, 82.5][j],
            [0.98, 0.8, 0.6][j],
            204,
        )
    else:
        txt(k, 24, 146, 106, c)
        wave(28, 203, 238, 56, k, c if active else accent, res=232)


caps = {
    (j, a, d): stamp(294, 280, lambda: keycap(j, a, d), 1.7)
    for j in range(3)
    for a in range(2)
    for d in range(3)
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


sleeves = [stamp(500, 500, lambda: cover(i), 1.6) for i in range(2)]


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


def title(j, t):
    title = [settings["title"], settings["sample_title"]][j]
    txt(title, 91, 125, 91, ink, limit=904)
    txt(
        [settings["artist"], settings["sample_artist"]][j],
        94,
        194,
        51,
        "#52514D",
        "r",
        limit=565,
    )
    meter([tempo, settings["source_range"]][j], 985, 190, 33, "#464541")
    spin(j, t, 540, 503, 475, 0.48 + 0.395 * sm(t / 1.15))


def sliceX(k):
    return L + D * (cuts[k] - start) / (B * 12)


def sliceW(k):
    return D * speed * ln[k] / 12


def ruler(x, y, w, n, major=4):
    for j in range(n + 1):
        h = 20 if j % major == 0 else 9
        rec(x + w * j / n - 1, y - h, 2, h, "#757B79" if h > 10 else "#484D4B")


def ribbon(j, u, k="", progress=0, openAmt=0, shrink=0):
    # The overview stays at a fixed position as the playback head jumps between edits.
    h = blend(211, 116, shrink)
    y = blend(310, 237, shrink)
    t = blend(117, 107, shrink)
    size = round(blend(33, 31, shrink))
    txt("Sample" if j else "Original", L, t + 21, 43, white)
    if u >= 0:
        meter("%.2f s" % (u * B), R, t + 19, size, dim)
    else:
        txt(settings["sample_artist"], R, t + 19, size, dim, "m", "r", limit=598)
    wave(L, y, D, h, "mix", "#757B7C" if j else "#666B6D", 8 * j, 12 if j else 8)
    ruler(L, y + h / 2 + 43, D, 48 if j else 32)
    if not j:
        for i in range(8):
            meter(
                str(i % 4 + 1),
                L + i * D / 8,
                y + h / 2 + 95,
                38,
                white if int(u) == i else dim,
                "l",
            )
    if j:
        for a in "BAC":
            x = sliceX(a)
            w = sliceW(a)
            c = col[a]
            f = 1 if a == k else 0.76 if k else 1
            light = mixc("#17191B", c, f)
            rec(
                x, y - h / 2 - 9, w, h + 18, mixc("#17191B", c, 0.24 if a == k else 0.1)
            )
            wave(x, y, w, h, a, light)
            line(x, y - h / 2 - 10, x, y + h / 2 + 10, light, 3)
            line(x + w, y - h / 2 - 10, x + w, y + h / 2 + 10, light, 3)
            rec(x, y + h / 2 + 8, w, 4, light)
            if progress >= 0 and openAmt == 0:
                txt(a, x + w * 0.5, y + h / 2 + 95, 42, light, "b", "c")
        if k and progress < 1:
            pointer(sliceX(k) + sliceW(k) * progress, y - h / 2 - 14, h + 30)
    if u >= 0:
        px = L + u * D / (12 if j else 8)
        if not j:
            clip(L, y - h, px - L, 2 * h)
            wave(L, y, D, h, "mix", white, 0, 8)
            cv.restore()
        pointer(px, y - h / 2 - 16, h + 32)


def connector(k, X, Y, w):
    x = sliceX(k)
    width = sliceW(k)
    c = col[k]
    y = 310
    path = (
        sk.Path()
        .moveTo(x, y)
        .cubicTo(x, Y - 40, X, y + 55, X, Y)
        .lineTo(X + w, Y)
        .cubicTo(X + w, y + 55, x + width, Y - 40, x + width, y)
        .close()
    )
    cv.drawPath(
        path, grad(0, y, 0, Y, [mixc("#131516", c, 0.035), mixc("#131516", c, 0.18)])
    )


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


def solo(name, u):
    single = name == "speed"
    slot = 3 if single else 2
    i = int(u >= slot)
    k = "A" if single else "BC"[i]
    c = col[k]
    v = u - i * slot
    z = sm((u - 2.28) / 0.69) if single else 1
    n = ln[k] * (speed if single and i == 0 else 1)
    f = v / n
    on = f < 1
    ribbon(1, -1, k, f, openAmt=1, shrink=1)
    w = (D - 8) * ln[k] / 2.5 * (speed + (1 - speed) * z)
    connector(k, L, 474, w)
    sampleblock(k, L, 474, w, 205)
    if on:
        clip(L - 1, 471, w * f + 1, 215)
        sampleblock(k, L, 474, w, 205, lit=True)
        cv.restore()
        pointer(L + w * f, 457, 238)
    txt(k, L, 805, 94, c)
    if single:
        txt("Speed", L + 95, 799, 47, white, "r")
        meter("%d%%" % round(100 * (1 - (1 - speed) * z)), R, 806, 77, white)
    else:
        meter(["1.5 beats", "1 beat"][i], R, 800, 58, white)
    return [float(a == k and on) for a in "ABC"]


def current(pattern, u):
    for t, k, n in pattern:
        if t <= u < t + n:
            return t, k, n
    return 0, "", 0


def ticks(y, x=L, w=D):
    for i in range(4):
        meter(str(i + 1), x + i * w / 4, y, 31, dim, "l")


def bar(pat, v, y, h, x=L, w=D, letters=True):
    unit = w / 4
    rec(x, y, w, h, "#222628", 5)
    for i in range(9):
        rec(
            x + unit * i / 2 - 1,
            y - 13,
            2,
            h + 21,
            "#555B5B" if i % 2 == 0 else "#353B3C",
        )
    for t, k, n in pat:
        if t >= 4 or t < 0:
            continue
        hit = t <= v < t + n
        sampleblock(k, x + unit * t + 3, y, unit * n - 6, h, n / ln[k], hit, letters)
    if 0 <= v < 4 and y != 335:
        pointer(x + unit * v, y - 11, h + 23)


def half(i, pat):
    return [(t - i * 4, k, n) for t, k, n in pat if i * 4 <= t < (i + 1) * 4]


def grid(name, u):
    pat = {"repeat": rep, "straight": straight, "shift": p1, "short": p2, "join": seq}[
        name
    ]
    t, k, n = current(pat, u)
    if name == "shift":
        f = sm((u - 0.1) / 1.7)
        pat = straight[:2] + [(4, "A", 2 + f * 0.5), (6 + f * 0.5, "B", 1.5)]
    if name == "join":
        txt("Four-bar loop", L, 153, 57)
        meter(tempo, R, 151, 33, dim)
        ticks(231)
        for i in range(4):
            bar(half(i, pat), u - 4 * i, 263 + i * 149, 119)
    else:
        ribbon(1, -1, k, (u - t) / ln[k] if k else 0, shrink=1)
        if name == "repeat":
            txt("A", L, 481, 63, col["A"])
            meter("2 beats", R, 477, 44, white)
            line(L + 87, 464, R - 237, 464, "#4B4E4B", 2)
        if name == "straight":
            txt("B", L, 481, 63, col["B"])
            meter("Beat 3", R, 477, 44, white)
            line(L + 87, 464, R - 225, 464, "#4B4E4B", 2)
        if name == "shift":
            txt("B", L, 481, 63, col["B"])
            x = L + 88
            end = x + 118 + f * 229
            line(x, 460, end, 460, col["B"], 5)
            line(end - 18, 443, end + 1, 461, col["B"], 5)
            line(end - 18, 478, end + 1, 459, col["B"], 5)
            meter("+ ½ beat", R, 477, 44, white)
        if name == "short":
            txt("C", L, 481, 63, col["C"])
            meter("6 × 1 beat  +  ½ beat", R, 477, 39, white)
        ticks(548)
        for i in range(2):
            bar(half(i, pat), u - i * 4, 575 + i * 142, 112)
    return press(k, u - t, n)


def arrange(name, u):
    if name in ["speed", "pair"]:
        return solo(name, u)
    return grid(name, u)


def credit_screen(u):
    # Move through the sampler bezel into the same dark display.
    push = sm((u - 6.25) / 1.95)
    if push < 1:
        cv.save()
        cv.translate(W / 2, H / 2)
        cv.scale(1 + 0.89 * push, 1 + 0.89 * push)
        cv.translate(-W / 2, -H / 2 + 212 * push)
        place(board, 0, -top)
        finale(u, 126)
        alpha = sm((u - 6.4) / 1.58)
        rec(
            58,
            50,
            964,
            833,
            sk.Paint(Color=color("#101213"), Alphaf=alpha, AntiAlias=True),
            38,
        )
        cv.restore()
    else:
        cv.clear(color("#101213"))
    opacity = sm((u - 8.05) / 0.97) * (1 - sm((u - 15.02) / 0.95))
    if opacity > 0:
        txt(
            settings["credit"],
            W / 2,
            698,
            84,
            mixc("#101213", white, opacity),
            "r",
            "c",
            890,
        )


def frame(t):
    global cv
    surf = sk.Surface(W, H)
    cv = surf.getCanvas()
    beat = t / B
    if beat >= 126:
        credit_screen(beat - 126)
        return surf.makeImageSnapshot()
    o = 0
    for name, d in scenes:
        if beat < o + d:
            break
        o += d
    u = beat - o
    move = sm((beat - 18.06) / 1.16)
    cv.save()
    cv.translate(0, -top * move)
    place(board, 0, 0)
    if move < 1:
        title(int(beat >= 8), u * B)
    cv.translate(0, top)
    if beat < 20:
        ribbon(int(beat >= 8), u, shrink=move)
        if move:
            for j, a in enumerate("ABC"):
                dt = beat - 18.46 - 0.23 * "BAC".index(a) - 0.83
                place(caps[j, 0, 2] if dt < 0 else caps[j, 0, 0], 65 + j * 328, 961)
                if 0 <= dt < 0.34:
                    place(caps[j, 1, 0], 65 + j * 328, 965, 294, 275, 1 - sm(dt / 0.34))

            for a in "ABC":
                x = sliceX(a)
                w = sliceW(a)
                time = sm((beat - 18.46 - 0.23 * "BAC".index(a)) / 0.96)
                X = blend(x, 68 + 328 * "ABC".index(a), time)
                Y = blend(252 - 65, 968, time)
                if 0.002 < time < 0.98:
                    sampleblock(
                        a,
                        X,
                        Y,
                        blend(w, 290, time),
                        blend(116, 235, time),
                        lit=True,
                        letter=True,
                    )
    elif beat < 78:
        pads(arrange(name, u))
    else:
        later(name, o, d, u)
    cv.restore()
    return surf.makeImageSnapshot()


def review(times, path="decktest"):
    s = Image.new("RGB", (4 * 324, 405 * math.ceil(len(times) / 4)), "#464646")
    for i, t in enumerate(times):
        im = frame(t * B)
        pic = Image.fromarray(im.toarray(colorType=sk.ColorType.kRGBA_8888_ColorType))
        pic.save("test%d.png" % i)
        s.paste(
            pic.resize((324, 405), Image.Resampling.LANCZOS),
            (324 * (i % 4), 405 * (i // 4)),
        )
    s.save(path + ".jpg", quality=94)


def press(k, u, n):
    return [
        0
        if a != k
        else 1
        - 0.22 * sm(u / 0.6)
        - 0.58 * sm((u - n + min(0.31, n * 0.41)) / min(0.31, n * 0.41))
        for a in "ABC"
    ]


def stripes(x, y, w, h, key, o, d, u, c):
    wave(x, y, w, h, key, mixc("#101010", c, 0.46), o, d)
    clip(x, y - h / 2, w * clamp(u / d), h)
    wave(x, y, w, h, key, c, o, d)
    cv.restore()


def kitPulses(u, allOn):
    def decay(t):
        return max(0, 1 - sm(t / 0.55))

    return [
        decay(u % 1),
        decay((u - 1 + 0.009) % 2) if allOn or u >= 2.98 else 0,
        max(0.96 * decay((u - 0.50) % 1), 0.48 * decay((u - 0.754) % 1))
        if allOn or u >= 4.5
        else 0,
    ]


def drums(o, u, duck):
    txt("Kick + " + settings["instrument"].lower() if duck else "Drums", L, 153, 58)
    meter(tempo, R, 152, 34)
    v = kitPulses(u, duck)
    if not duck:
        for i in range(8):
            x = L + D * i / 8
            meter(str(i % 4 + 1), x + 6, 236, 33, white if i == int(u) else dim, "l")
            for j in range(3):
                n = j == 0 or j == 1 and i in [3, 5, 7] or j == 2 and i >= 4
                z = x + 56 * (j == 2)
                rec(x + 2, 260 + j * 52, D / 8 - 5, 43, "#2F3334", 5)
                if n:
                    c = palette[j]
                    hit = 0 <= u - i - 0.5 * (j == 2) < 0.45
                    rec(
                        z + 3,
                        260 + j * 52,
                        47,
                        43,
                        c if hit else mixc(black, c, 0.65),
                        4,
                    )
        pointer(L + D * u / 8, 250, 173)
    else:
        txt(settings["instrument"], L, 237, 39, white, "r")
        meter("Ducking", R, 235, 33)
        wave(L, 354, D, 143, "Horns", "#CAD2C9", o, 8)
        pts = []
        for i in range(881):
            t = (i % 110) / 110 * B
            amp = 1 - 0.86 * np.exp(-((t / 0.118) ** 1.48))
            pts.append((L + i, 408 - 145 * amp))
        path = sk.Path().addPoly(pts, False)
        cv.drawPath(
            path,
            sk.Paint(
                Style=sk.Paint.kStroke_Style,
                StrokeWidth=4,
                Color=color(palette[0]),
                AntiAlias=True,
            ),
        )
        pointer(L + D * u / 8, 264, 168)
    for j, key in enumerate(["Kick", "Clap", "Hi-hat"]):
        y = 505 + 132 * j
        c = palette[j]
        for i in range(9):
            x = L + D * i / 8
            line(x, y - 60, x, y + 60, "#343738")
        line(L, y, R, y, "#414344")
        stripes(L, y, D, 100, key, o, 8, u, c)
    pointer(L + D * u / 8, 446, 391)
    pads(v, True)


@lru_cache(None)
def spec():
    y = bus["Horns"][b(94) : b(110)]
    N = 4096
    z = np.lib.stride_tricks.sliding_window_view(np.pad(y, (N // 2, N // 2)), N)[::800]
    z = abs(np.fft.rfft(z * np.hanning(N), axis=1)) / N
    freq = np.geomspace(65, 19100, 65)
    z = np.array(
        [
            z[:, round(f * N / sr) : max(round(f * N / sr) + 1, round(F * N / sr))].max(
                axis=1
            )
            for f, F in zip(freq, freq[1:])
        ]
    ).T
    return uniform_filter1d(
        np.clip((20 * np.log10(z + 1e-6) + 78) / 53, 0, 1), size=5, axis=0
    )


def sweep(u):
    f = 360 * (16000 / 360) ** min(1, int(b(u) / 240) * 240 / b(14))
    txt("Low-pass filter", L, 158, 57)
    meter(
        "%.0f Hz" % f if f < 1000 else "%.2f kHz" % (f / 1000), R, 156, 42, palette[0]
    )

    def xp(v):
        return L + D * math.log(v / 65) / math.log(19100 / 65)

    for i in range(5):
        line(L, 233 + i * 92, R, 233 + i * 92, "#313537", 1.5)
    for i in [100, 500, 2000, 10000]:
        x = xp(i)
        line(x, 229, x, 608, "#353838")
        meter(str(i) if i < 1000 else str(i // 1000) + "k", x, 650, 32, dim, "c")
    t, k, n = current(seq, u)
    rows = spec()
    v = rows[min(len(rows) - 1, round(u * B * 60))]
    for i, a in enumerate(v):
        h = max(2, 346 * a)
        x = L + i * D / 64
        rec(x, 601 - h, D / 64 - 3, h, col[k] if x < xp(f) else "#53585B", 2)
    path = sk.Path()
    for i in range(260):
        x = 65 * (19100 / 65) ** (i / 259)
        y = 235 + min(366, 10 * math.log10(1 + (x / f) ** 4) * 8)
        if i == 0:
            path.moveTo(xp(x), y)
        else:
            path.lineTo(xp(x), y)
    cv.drawPath(
        path,
        sk.Paint(
            Style=sk.Paint.kStroke_Style,
            StrokeWidth=5,
            Color=color(white),
            AntiAlias=True,
        ),
    )
    line(xp(f), 223, xp(f), 610, white, 3)
    dot(xp(f), 259, 15, black)
    dot(xp(f), 259, 11, white)
    i = int(u // 4)
    if u < 15:
        bar(
            [
                (t, a, min(n, 15 - t - i * 4))
                for t, a, n in half(i, seq)
                if t + i * 4 < 15
            ],
            u % 4,
            711,
            114,
        )
        pads(press(k, u - t, n))
    else:
        rec(L, 710, D, 114, "#252727", 6)
        line(L, 767, R, 767, "#737572", 2)
        pointer(L + D * u % D, 708, 118)
        pads([0, 0, 0])


def finale(u, first=110):
    place(art[0], L, 98, 169)
    txt(settings["title"], 303, 176, 72, limit=656)
    txt(settings["artist"], 305, 246, 42, dim, "r", limit=425)
    meter(tempo, R, 245, 31, dim)
    i = int(u // 4)
    v = u % 4
    t, k, n = current(seq, u)
    txt(settings["instrument"], L, 405, 38, white, "r", limit=150)
    bar(half(i, seq), v, 335, 109, 269, R - 269)
    x = 269
    w = R - x
    for j, key in enumerate(["Kick", "Clap", "Hi-hat", "Bass"]):
        y = 515 + j * 91
        txt(key, L, y + 13, 38, white, "r")
        for r in range(5):
            line(x + r * w / 4, y - 40, x + r * w / 4, y + 40, "#3A3D3D")
        line(x, y, R, y, "#3E4343", 1)
        stripes(x, y, w, 72, key, first + 4 * i, 4, v, white if j < 3 else "#BEA4FE")
    pointer(x + w * v / 4, 322, 510)
    pads(press(k, u - t, n))


def later(name, o, d, u):
    if name in ["drums", "duck"]:
        drums(o, u, name == "duck")
    elif name == "filter":
        sweep(u)
    else:
        finale(u)


fps = 30


def render():
    output = "../Sampler.mp4"
    args = [
        "ffmpeg",
        "-v",
        "error",
        "-y",
        "-f",
        "rawvideo",
        "-pixel_format",
        "bgra",
        "-video_size",
        "1080x1350",
        "-framerate",
        str(fps),
        "-i",
        "pipe:0",
        "-i",
        "mix.wav",
        "-map",
        "0:v",
        "-map",
        "1:a",
        "-vf",
        "scale=out_color_matrix=bt709,format=yuv420p",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "14",
        "-color_primaries",
        "bt709",
        "-colorspace",
        "bt709",
        "-color_trc",
        "bt709",
        "-c:a",
        "aac",
        "-b:a",
        "256k",
        "-af",
        "volume=-1dB",
        "-movflags",
        "+faststart",
        output,
    ]
    with subprocess.Popen(args, stdin=subprocess.PIPE) as pipe:
        for i in range(math.ceil(total * B * fps)):
            pipe.stdin.write(np.asarray(frame(i / fps)))
            if i % 300 == 0:
                print(i, flush=True)
        pipe.stdin.close()
        if pipe.wait():
            raise RuntimeError("Failed to encode")


if __name__ == "__main__":
    if "render" in sys.argv:
        render()
    else:
        review(
            [
                3,
                13,
                21,
                24,
                28,
                36.6,
                45.9,
                49,
                59.1,
                72,
                83,
                89,
                96,
                105,
                112,
                124,
                128,
                133,
                136,
                141,
            ],
            "sheet",
        )
