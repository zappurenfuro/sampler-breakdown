from pathlib import Path
import numpy as np, soundfile as sf
from scipy.signal import butter, sosfilt, resample_poly
from scipy.ndimage import maximum_filter1d, uniform_filter1d
import json, struct
from fractions import Fraction

ROOT = Path(__file__).resolve().parent
import os

os.chdir(ROOT)
sr = 48000
settings = json.loads(Path("settings.json").read_text(encoding="utf-8-sig"))
B = 60 / settings["bpm"]


def b(i):
    return round(i * B * sr)


def sec(t):
    return round(t * sr)


speed = settings["speed"]
rate = Fraction(str(speed)).limit_denominator(10000)
start = 0.0
cuts = settings["cut_start_seconds"]
levels = settings["track_gain_db"]
ln = {"A": 2.5, "B": 1.5, "C": 1}
p1 = [(0, "A", 2), (2, "A", 2), (4, "A", 2.5), (6.5, "B", 1.5)]
p2 = [(i, "C", 1) for i in range(6)] + [(6, "C", 0.5), (6.5, "B", 1.5)]
seq = p1 + [(8 + i, k, n) for i, k, n in p2]
straight = [(0, "A", 2), (2, "A", 2), (4, "A", 2), (6, "B", 1.5)]
rep = [(i, "A", 2) for i in range(0, 8, 2)]
scenes = [
    ("record", 8),
    ("source", 12),
    ("speed", 6),
    ("repeat", 8),
    ("pair", 4),
    ("straight", 8),
    ("shift", 8),
    ("short", 8),
    ("join", 16),
    ("drums", 8),
    ("duck", 8),
    ("filter", 16),
    ("final", 16),
    ("final", 16),
]
total = sum(d for k, d in scenes)


def filt(y, f, kind="low", order=2):
    return sosfilt(butter(order, f, kind, fs=sr, output="sos"), y, axis=0)


def fade(y, attack=0.002, tail=0.008):
    y = y.copy()
    for dur, seg in [(attack, y), (tail, y[::-1])]:
        n = min(len(y), sec(dur))
        if n:
            seg[:n] *= (0.5 - 0.5 * np.cos(np.linspace(0, np.pi, n)))[:, None]
    return y


def stereo(y, pan=0):
    return y[:, None] * np.array([1 - pan, 1 + pan])


def norm(y, rms):
    return y * (rms / max(1e-8, np.std(y)))


def add(bus, at, y):
    i = b(at)
    a = bus[i : i + len(y)]
    a += y[: len(a)]


def write_midi(kit):
    # Keep pad gates, tempo and the visible strips on one beat grid.
    def vlq(n):
        data = [n & 127]
        while n > 127:
            n >>= 7
            data.insert(0, 128 | (n & 127))
        return bytes(data)

    body = (
        bytes.fromhex("00 ff 51 03")
        + round(B * 1e6).to_bytes(3, "big")
        + bytes.fromhex("00 ff 58 04 04 02 18 08")
    )
    last = 0
    for at, key, d in seq:
        note = {"A": 36, "B": 38, "C": 40}[key]
        tick = round(at * 480)
        body += (
            vlq(tick - last)
            + bytes([144, note, 112])
            + vlq(round(d * 480))
            + bytes([128, note, 0])
        )
        last = tick + round(d * 480)
    body += vlq(16 * 480 - last) + bytes.fromhex("ff 2f 00")
    (kit / "Horns.mid").write_bytes(
        b"MThd"
        + struct.pack(">IHHH", 6, 0, 1, 480)
        + b"MTrk"
        + struct.pack(">I", len(body))
        + body
    )


def make():
    x, fs = sf.read("source.wav", always_2d=True)
    intro, fi = sf.read("opening.wav", always_2d=True)
    if not (
        fs == fi == sr
        and x.shape[1] == intro.shape[1] == 2
        and len(x) >= b(12)
        and len(intro) >= b(8)
    ):
        raise ValueError(
            f"Use 48 kHz stereo files. Need {b(8)} opening and {b(12)} source frames."
        )
    for key in "ABC":
        if not 0 <= cuts[key] <= 12 * B - ln[key] * B * speed:
            raise ValueError(
                "Move the start of cut " + key + " inside the source excerpt."
            )
    main = np.zeros((b(total), 2))
    layers = {
        k: np.zeros_like(main) for k in ["Horns", "Kick", "Clap", "Hi-hat", "Bass"]
    }
    source = fade(x[sec(start) : sec(start) + b(12)], 0.006, 0.012)

    def cut(k, n=None, ratio=speed):
        size = round((n or ln[k]) * B * sr * speed / ratio)
        src = x[sec(cuts[k]) : sec(cuts[k]) + round(size * ratio)]
        y = (
            src
            if ratio == 1
            else resample_poly(
                src, rate.denominator, rate.numerator, axis=0, window=("kaiser", 8.5)
            )
        )
        return fade(y[:size], 0.002, 0.012)

    kit = ROOT.parent / "Sampler"
    kit.mkdir(exist_ok=True)
    write_midi(kit)
    for key in "ABC":
        sf.write(kit / (key + ".wav"), cut(key), sr, subtype="PCM_24")
    rng = np.random.default_rng(91)

    def time(d):
        return np.arange(sec(d)) / sr

    t = time(0.46)
    ph = (
        2
        * np.pi
        * (49 * t + 1.8 * (1 - np.exp(-t / 0.024)) + 0.36 * (1 - np.exp(-t / 0.002)))
    )
    kick = (
        np.sin(ph) * np.exp(-t * 6.7)
        + 0.105 * np.sin(2 * ph) * np.exp(-t * 13)
        + 0.12 * rng.normal(size=len(t)) * np.exp(-t * 640)
    )
    kick = fade(stereo(np.tanh(kick * 1.65) * 0.439), 0.0005, 0.07)

    def noise(t, lo, hi):
        y = filt(rng.normal(size=len(t)), [lo, hi], "bandpass")
        return y / np.std(y)

    t = time(0.32)
    clap = np.zeros((len(t), 2))
    for offset in [0, 0.009, 0.019, 0.032]:
        u = t - offset
        clap += stereo(
            noise(t, 800, 7600) * np.exp(-np.maximum(0, u) * 160) * (u >= 0) * 0.099,
            rng.uniform(-0.3, 0.3),
        )
    for i in range(2):
        clap[:, i] += (
            0.075
            * noise(t, 1050, 9500)
            * np.exp(-np.maximum(t - 0.024, 0) * 24)
            * (t > 0.024)
        )
    clap = fade(clap, 0.0006, 0.02)

    def hat(i, op):
        t = time(0.21 if op else 0.085)
        y = noise(t, 6700, 16300) + 0.27 * noise(t, 10200, 18500)
        return fade(
            stereo(
                y * np.exp(-t * (24 if op else 83)) * (0.080 if op else 0.038),
                0.16 if i % 2 else -0.16,
            ),
            0.001,
            0.016,
        )

    def bass(freq, d):
        t = np.arange(b(d)) / sr
        th = 2 * np.pi * freq * t
        return fade(
            stereo(
                0.15
                * np.tanh(
                    1.35 * np.sin(th) + 0.35 * np.sin(2 * th) + 0.15 * np.sin(3 * th)
                )
                * np.exp(-t * 1.6)
            ),
            0.008,
            0.05,
        )

    pos = 0
    for name, d in scenes:
        if name == "record":
            add(main, 0, norm(fade(intro[: b(8)], 0.004, 0.024), 0.146))
        if name == "source":
            add(main, pos, norm(source, 0.141))
        if name == "speed":
            for j, r in enumerate([1, speed]):
                add(main, pos + j * 3, cut("A", ratio=r))
        if name == "pair":
            for j, k in enumerate("BC"):
                add(main, pos + j * 2, cut(k))
        pattern = {
            "repeat": rep,
            "straight": straight,
            "shift": p1,
            "short": p2,
            "join": seq,
            "duck": p1,
            "filter": seq,
            "final": seq,
        }.get(name, [])
        for i, k, n in pattern:
            add(layers["Horns"], pos + i, cut(k, n))
        if name in ["drums", "duck", "filter", "final"]:
            for i in range(d):
                if name == "filter" and i >= 15:
                    continue
                add(layers["Kick"], pos + i, kick)
                if (name != "drums" or i >= 2) and i % 2:
                    add(layers["Clap"], pos + i - 0.009, clap)
                if name != "drums" or i >= 4:
                    add(layers["Hi-hat"], pos + i + 0.5, hat(i, True))
                    add(layers["Hi-hat"], pos + i + 0.754, hat(i, False) * 0.69)
                if name in ["filter", "final"]:
                    f = settings["bass_hz"][2 if i % 8 >= 6 else int(i >= 8)]
                    add(layers["Bass"], pos + i + 0.355, bass(f, 0.625))
                    if name == "final" and i % 4 == 1:
                        add(layers["Clap"], pos + i + 0.75, clap * 0.27)
        pos += d
    h = layers["Horns"]
    for lo, hi in [(26, 34), (38, 78)]:
        part = h[b(lo) : b(hi)]
        part[:] = filt(part, 52, "high") * 0.98
    lo = 86
    part = h[b(lo) :]
    part[:] = filt(part, 132, "high", 3)
    # Duck the sample under each kick with a fast onset and a curved release.
    t = np.arange(len(part)) / sr
    env = 1 - 0.86 * np.exp(-(((t % B) / 0.118) ** 1.48))
    for i in range(lo + 1, total):
        ix = b(i) - b(lo)
        env[ix - 145 : ix] = np.linspace(env[ix - 145], 0.14, 145)
    part *= env[:, None] * 1.17
    # Variable low-pass on the horns. Open over 15 beats, then a one-beat rest.
    z = h[b(94) : b(110)]
    for i in range(0, len(z), 240):
        f = 360 * (16000 / 360) ** min(1, i / b(14))
        if i == 0:
            state = np.zeros((1, 2, 2))
        z[i : i + 240], state = sosfilt(
            butter(2, f, fs=sr, output="sos"), z[i : i + 240], axis=0, zi=state
        )
    z[b(15) :] = 0
    z[b(15) - 480 : b(15)] *= np.linspace(1, 0, 480)[:, None]
    # Very short stereo room for the instrumental finish.
    for delay, amt, pan in [
        (0.047, 0.065, 0.6),
        (0.077, 0.05, -0.4),
        (0.119, 0.029, 0.4),
        (0.241, 0.05, -0.3),
        (0.365, 0.04, 0.3),
    ]:
        n = sec(delay)
        main[b(110) + n :] += h[b(110) : -n, ::-1] * amt * np.array([1 - pan, 1 + pan])
    for k, y in layers.items():
        y *= 10 ** (levels[k] / 20)
        main += y
        sf.write(k + ".wav", y, sr, subtype="PCM_16")
        loops = ROOT.parent / "Four-bar loop"
        loops.mkdir(exist_ok=True)
        sf.write(loops / (k + ".wav"), y[b(110) : b(126)], sr, subtype="PCM_24")
    main = fade(main, 0.004, 0.11)
    main[b(78) :] *= 0.90
    main = filt(main, 23, "high")
    peak = maximum_filter1d(abs(main).max(axis=1), size=2600)
    gain = uniform_filter1d(np.minimum(1.15, 0.91 / (peak + 1e-6)), size=1000)
    main = main * gain[:, None]
    main = 0.955 * np.tanh(main * 1.22)
    # Ease out during the last bar under the credit.
    end_fade = b(3.5)
    main[-end_fade:] *= np.cos(np.linspace(0, np.pi / 2, end_fade))[:, None] ** 2
    sf.write("mix.wav", main, sr, subtype="PCM_24")
    sf.write(loops / "Preview.wav", main[b(110) : b(126)], sr, subtype="PCM_24")
    print(total, len(main) / sr, main.min(), main.max())
    pos = 0
    for name, d in scenes:
        print(
            name,
            round(pos * B, 2),
            round(20 * np.log10(np.std(main[b(pos) : b(pos + d)])), 1),
        )
        pos += d


if __name__ == "__main__":
    make()
