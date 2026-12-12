from pathlib import Path
import os, json, struct
import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfilt, resample_poly
from scipy.ndimage import maximum_filter1d, uniform_filter1d
from fractions import Fraction

root = Path(__file__).resolve().parent
os.chdir(root)
cfg = json.loads(Path("settings.json").read_text(encoding="utf-8-sig"))
sr = 48000
B = 60 / cfg["bpm"]


def sec(t):
    return round(t * sr)


def b(n):
    return sec(n * B)


scenes = [
    ("original", 4),
    ("source", 8),
    ("A", 4),
    ("B", 4),
    ("filter", 4),
    ("break", 4),
    ("kit", 4),
    ("strings", 4),
    ("hook", 4),
    ("full", 8),
    ("beat", 8),
    ("end", 16),
]
total = sum(d for k, d in scenes)
layers = ["Piano", "Bass", "Kick", "Snare", "Hat", "Strings"]
notes = [("F#1", 46.249), ("F1", 43.654), ("Bb1", 58.27)]
basspat = [(0, 0, 1.84), (3, 1, 1), (4, 2, 1.84), (7, 1, 1)]
kickpat = [0, 0.5, 2, 4, 4.5, 6]
snarepat = [1, 3, 5, 7]
hatpat = [i * 0.5 for i in range(16)]
rates = cfg["rates"]


def read(k):
    return sf.read(k + ".wav")[0]


def norm(y, level):
    return y * (level / max(np.std(y), 1e-7))


def fade(y, att=0.003, end=0.025):
    y = y.copy()
    for arr, d in [(y, att), (y[::-1], end)]:
        n = min(sec(d), len(y))
        arr[:n] *= np.sin(np.linspace(0, np.pi / 2, n))[:, None] ** 2
    return y


def filt(y, f, mode="low", order=2):
    return sosfilt(butter(order, f, mode, fs=sr, output="sos"), y, axis=0)


def pitch(x, rate):
    ratio = Fraction(rate).limit_denominator(3000)
    return resample_poly(x, ratio.denominator, ratio.numerator, axis=0)


def panmono(y):
    return np.repeat(y.mean(1, keepdims=True), 2, axis=1)


def add(bus, t, x):
    z = bus[b(t) : b(t) + len(x)]
    z += x[: len(z)]


def midi(kit):
    def q(n):
        data = [n & 127]
        while n > 127:
            n >>= 7
            data.insert(0, (n & 127) | 128)
        return bytes(data)

    def track(name, events):
        body = (
            bytes.fromhex("00 ff 51 03")
            + round(B * 1e6).to_bytes(3, "big")
            + bytes.fromhex("00 ff 58 04 04 02 18 08")
        )
        pairs = []
        last = 0
        for t, note, d, v in events:
            for base in [0] if name == "Strings" else [0, 8]:
                pairs.extend(
                    [
                        (round((base + t) * 480), 144, note, v),
                        (round((base + t + d) * 480), 128, note, 0),
                    ]
                )
        for time, ev, note, v in sorted(pairs):
            body += q(time - last) + bytes([ev, note, v])
            last = time
        body += q(16 * 480 - last) + bytes.fromhex("ff 2f 00")
        (kit / (name + ".mid")).write_bytes(
            b"MThd"
            + struct.pack(">IHHH", 6, 0, 1, 480)
            + b"MTrk"
            + struct.pack(">I", len(body))
            + body
        )

    track("Piano", [(0, 36, 4, 120), (4, 38, 4, 120)])
    track("Bass", [(i, [30, 29, 34][key], d, 116) for i, key, d in basspat])
    track(
        "Break",
        [(i, 36, 0.43, 86 if i % 1 else 120) for i in kickpat]
        + [(i, 38, 0.48, 116) for i in snarepat]
        + [(i - 0.092 / B, 35, 0.139, 116) for i in (2, 4, 6)]
        + [
            (
                i + (0.015 if i % 2 == 1.5 else 0.003),
                46 if i % 1 else 42,
                0.43,
                112 if i % 1 else (65 if not i % 2 else 18),
            )
            for i in hatpat
        ],
    )
    track("Strings", [(0, 40, 4, 112), (4, 40, 4, 112)])


def make():
    mix = np.zeros((b(total), 2))
    stem = {k: np.zeros_like(mix) for k in layers}
    p = read("jessica")
    dirty = read("dirty")
    st = read("quincy")
    point = sec(cfg["piano_start"])
    raw = p[point : point + round(b(4) * rates[0])]
    a, bp = [fade(panmono(pitch(raw, r)[: b(4)]), 0.004, 0.036) for r in rates]

    pulse = raw[: sec(0.314)]

    from scipy.signal import stft, istft
    from scipy.ndimage import gaussian_filter

    record = read("instrumental")
    hits = read("intro_hits")

    def segment(x, t, d):
        return x[sec(t) : sec(t) + sec(d)]

    def mono(x):
        return np.repeat(x[:, None], 2, axis=1)

    def tone(y, ref):
        # Smooth energy envelopes from the record guide the EQ. All phases
        # and fine harmonic structure come from the resampled piano.
        def spec(x):
            return stft(x.mean(1), sr, nperseg=4096, noverlap=3712)

        f, _, z = spec(y)
        _, _, guide = spec(ref)

        def env(z):
            return np.sqrt(gaussian_filter(abs(z) ** 2, (3.2, 5.0)) + 1e-11)

        trim = np.interp(
            f,
            [0, 170, 245, 310, 410, 650, 800, 1000, 1250, 1500, 1850, 2450, 3100, 5000],
            [
                0,
                0.056,
                0.27,
                0.85,
                0.66,
                0.75,
                0.96,
                1.01,
                1.0,
                0.63,
                0.33,
                0.15,
                0.055,
                0,
            ],
        )
        gain = np.minimum(116, env(guide) / env(z)) * trim[:, None]
        out = istft(z * gain, sr, nperseg=4096, noverlap=3712)[1][: len(y)]
        return fade(mono(out), 0.002, 0.018)

    A, Bp = [tone(y, record[b(i) : b(i) + len(y)]) for i, y in ((0, a), (4, bp))]

    def sub(idx, d, low=True):
        y = panmono(pitch(pulse, notes[idx][1] / 311.1)[: b(d)])
        if not low:
            return fade(norm(y, 0.18), 0.005, 0.025)
        # Reinforce the second and third harmonics above the sub pulse.
        h = filt(y, [70, 157], "bandpass", 3)
        h = h + 0.7 * filt(np.tanh(norm(y, 1.8)), [106, 159], "bandpass", 3) * 0.014
        t = np.arange(len(y))[:, None] / sr
        # A second voice made from the same note holds steady below the line.
        body = filt(panmono(pitch(pulse, 48.35 / 311.1)[: len(y)]), 56, "low", 5)

        def even(x, d):
            level = np.sqrt(np.maximum(0, uniform_filter1d(x * x, size=3850, axis=0)))
            return x * d / np.maximum(np.median(level) * 0.35, level)

        y = (
            even(h, [0.131, 0.122, 0.126][idx]) * (1 - 0.22 * t)
            + even(body, 0.233) * (1 - 0.27 * t)
            + even(filt(y, [112, 166], "bandpass", 4), 0.073) * (1 - 0.52 * t)
        )
        return fade(y, 0.031, 0.036)

    def drum(t, d, r):
        return fade(panmono(pitch(segment(dirty, t - 5.558, d), r)), 0.0007, 0.032)

    # Retain the source break under the exposed, processed hits from the intro.
    bh = drum(8.74, 0.229, 0.859)
    bs = drum(8.447, 0.251, cfg["drum_speed"])
    bk = drum(7.879, 0.253, 0.875)

    def layer(x, extra):
        x = x.copy()
        x[: min(len(x), len(extra))] += extra[: len(x)]
        return x

    hat = fade(
        layer(
            panmono(segment(hits, 0.003, 0.283)) * 0.92,
            norm(filt(bh, 1500, "high"), 0.023),
        ),
        0.0008,
        0.027,
    )
    snap = panmono(segment(hits, 0.640, 0.306))
    snare = fade(layer(snap * 1.36, norm(bs, 0.126)), 0.0007, 0.033)
    # Recover the kick's low tail at beat three, after the bass drops out.
    tail = filt(panmono(segment(record, 2 * B - 0.001, 0.305)), 106, "low", 5)
    kick = fade(layer(tail * 1.04, norm(filt(bk, 95, "high"), 0.086)), 0.001, 0.03)
    # A muted low pickup lands just before the heavy kicks.
    pickup = fade(
        filt(panmono(segment(record, 2 * B - 0.092, 0.09)), 224, "low", 4), 0.005, 0.007
    )
    from scipy.signal import sosfiltfilt

    def band(x, l, h):
        return sosfiltfilt(
            butter(3, [l, h], "bandpass", fs=sr, output="sos"), x, axis=0
        )

    snare = 0.98 * np.tanh(snare * 1.26)
    snare = fade(
        snare * 0.82
        - band(snare, 270, 1150) * 0.30
        - band(snare, 3300, 9000) * 0.38
        + band(snare, 1370, 2600) * 0.105,
        0.001,
        0.018,
    )
    hat = hat * 0.72

    # Reintroduce the short, unevenly spaced clicks on the sample.
    def texture(offset):
        z = np.zeros_like(A)
        for a0 in (
            [0.119, 0.207, 0.484, 0.767, 1.194, 1.753, 2.095]
            if offset == 0
            else [0.143, 0.266, 0.492, 0.855, 1.188, 1.762, 2.136]
        ):
            x = segment(record, offset * B + a0 - 0.012, 0.036)
            z[sec(a0 - 0.012) : sec(a0 - 0.012) + len(x)] += fade(
                filt(panmono(x), [560, 6200], "bandpass"), 0.006, 0.009
            )
        return z

    A = A + texture(0) * 1.32
    Bp = Bp + texture(4) * 1.32
    # Blend offbeat room sound under the sharper closed hat.
    room = fade(
        filt(panmono(segment(record, B * 6.5, 0.26)), [1650, 7200], "bandpass"),
        0.001,
        0.032,
    )
    strings = norm(
        fade(
            filt(
                panmono(
                    pitch(st[sec(cfg["string_start"]) :], cfg["string_speed"])[: b(4)]
                ),
                365,
                "high",
                3,
            ),
            0.004,
            0.025,
        ),
        0.065,
    )
    pads = {
        "Offbeat": layer(hat * 0.84, room * 0.61),
        "Pickup": pickup,
        "A": A,
        "B": Bp,
        "C": sub(0, 1.85),
        "Kick": kick,
        "Snare": snare,
        "Hat": hat,
        "Strings": strings,
    }
    kit = root.parent / "Sampler"
    kit.mkdir(exist_ok=True)
    midi(kit)
    for name, y in pads.items():
        sf.write(
            kit / (name + ".wav"),
            y / max(1, np.max(abs(y)) / 0.96),
            sr,
            subtype="PCM_24",
        )
    add(mix, 0, fade(read("opening"), 0.002, 0.016) * 0.77)
    add(mix, 4, norm(fade(p[: b(8)], 0.009, 0.019), 0.122))
    # One pass of A and B. No intervening dry or combined replay.
    for i, y in enumerate([A, Bp]):
        add(
            mix,
            12 + 4 * i,
            norm(fade(0.56 * y + norm(filt([a, bp][i], 194, "high"), 0.055)), 0.111),
        )
    add(mix, 20, norm(fade(pulse), 0.116))
    add(mix, 21, sub(0, 1, False))
    add(mix, 22, sub(0, 1.84))
    add(mix, 24, norm(fade(dirty[sec(1.746) : sec(1.746) + b(4)], 0.003, 0.018), 0.126))
    add(mix, 32, norm(fade(st[: b(4)], 0.003, 0.035), 0.106))

    def loop(t, d, keys=False, bass=False, drums=True, fx=False, nokick=False):
        if keys:
            add(stem["Piano"], t, A)
            add(stem["Piano"], t + 4, Bp)
        if bass:
            for i, j, gate in basspat:
                add(stem["Bass"], t + i, sub(j, gate))
        if drums:
            if not nokick:
                for i in kickpat:
                    if i < d:
                        if i % 1:
                            add(stem["Kick"], t + i, kick * 0.69)
                        else:
                            if i > 0 or t >= 48:
                                add(stem["Kick"], t + i - 0.092 / B, pickup)
                            add(stem["Kick"], t + i, kick)
            for i in snarepat:
                if i < d:
                    add(stem["Snare"], t + i, snare)
            for i in hatpat:
                if i < d:
                    lag = 0.015 if i % 2 == 1.5 else 0.003
                    x = hat * (0.84 if i % 1 else 0.49 if not i % 2 else 0.12)
                    if i % 1:
                        x = layer(x, room * 0.61)
                    add(stem["Hat"], t + i + lag, x)
        if fx:
            for i in range(0, d, 4):
                add(stem["Strings"], t + i, strings)

    loop(28, 4)
    loop(36, 4, fx=True, nokick=True)
    loop(40, 8, True, True, True, True)
    loop(48, 8, True, True, True)
    loopdir = root.parent / "Four-bar loop"
    loopdir.mkdir(exist_ok=True)
    for name, y in stem.items():
        y *= 10 ** (cfg["gain_db"][name] / 20)
        sf.write("stem_" + name + ".wav", y * 0.60, sr, subtype="PCM_16")
        sf.write(
            loopdir / (name + ".wav"), y[b(40) : b(56)] * 0.60, sr, subtype="PCM_24"
        )
        mix += y
    mix[b(28) : b(32)] *= 1.11
    mix[b(36) : b(40)] *= 1.2
    mix[b(40) : b(56)] *= 0.835
    # The actual record follows the rebuilt phrase on the next downbeat.
    add(mix, 56, fade(record, 0.001, 0.013) * 0.78)
    mix = filt(mix, 17, "high")
    peak = maximum_filter1d(abs(mix).max(axis=1), size=1950)
    gain = uniform_filter1d(np.minimum(1.06, 1.13 / (peak + 1e-6)), size=780)
    mix = mix * gain[:, None]
    mix = np.sign(mix) * (
        np.minimum(abs(mix), 0.73)
        + 0.22 * np.tanh(np.maximum(0, abs(mix) - 0.73) / 0.22)
    )
    mix = fade(mix, 0.002, B * 3.7)
    sf.write("mix.wav", mix, sr, subtype="PCM_24")
    sf.write(loopdir / "Preview.wav", mix[b(40) : b(56)], sr, subtype="PCM_24")
    t = 0
    for k, d in scenes:
        print(
            k,
            t,
            round(t * B, 2),
            round(20 * np.log10(np.std(mix[b(t) : b(t + d)])), 1),
            round(abs(mix[b(t) : b(t + d)]).max(), 2),
        )
        t += d


if __name__ == "__main__":
    make()
