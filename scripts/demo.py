"""Original synthetic fixture for local rendering and visual regression checks."""

from PIL import Image, ImageDraw, ImageFont
import numpy as np
import soundfile as sf


def generate(folder, cfg):
    sr = 48000
    rng = np.random.default_rng(51)
    cfg.update(
        title="Late Train",
        artist="Night Pattern",
        sample_title="Blue Keys",
        sample_artist="Night Pattern",
        instrument="Keys",
        credit="@zappu.ren",
        bpm=120,
        speed=0.9,
        bass_hz=[55, 49, 65.4],
        source_range="0:00–0:06",
        cut_start_seconds={"B": 0.45, "A": 2.25, "C": 4.5},
        source_note="Generated locally from oscillators and seeded noise for this demonstration.",
    )
    bg, black, yellow, red, blue = "#f3efe5", "#101317", "#ffe06b", "#ff724c", "#88baff"
    for j, tag in enumerate("ab"):
        im = Image.new("RGB", (600, 600), [black, blue][j])
        pen = ImageDraw.Draw(im)
        if not j:
            for n in range(12):
                x = 27 + 47 * n
                pen.polygon(
                    [(x, 535), (x + 17, 535), (x + 167, 152), (x + 150, 152)],
                    fill=[red, yellow, blue][n % 3],
                )
        else:
            for n in range(9):
                x = 27 + 64 * n
                y = 220 + 92 * np.sin(n * 0.82)
                pen.rounded_rectangle(
                    (x, y, x + 42, 540), radius=20, fill=[black, bg][n % 2]
                )
        pen.text(
            (24, 10),
            ["Late Train", "Blue Keys"][j],
            font=ImageFont.truetype(str(folder / "G700.ttf"), 86),
            fill=[bg, black][j],
        )
        im.save(folder / f"cover{tag}.png")
    src = np.zeros((6 * sr, 2))

    def synth(notes, length):
        t = np.arange(length) / sr
        env = (
            np.minimum(1, t / 0.006)
            * np.exp(-t * 3.5)
            * np.clip((t[-1] - t) / 0.03, 0, 1)
        )
        signal = np.zeros((len(t), 2))
        for j, note in enumerate(notes):
            f = 440 * 2 ** ((note - 69) / 12)
            ph = 2 * np.pi * f * t
            tone = np.sin(ph + 0.49 * np.sin(2 * ph) * np.exp(-t * 6)) + 0.19 * np.sin(
                ph * 2.01
            )
            signal += tone[:, None] * [1 - 0.11 * j, 0.69 + 0.11 * j]
        return signal * env[:, None] * 0.143

    chords = [[57, 60, 64, 71], [60, 64, 67, 74], [55, 59, 62, 69]]
    for n in range(13):
        ix = round(n * 0.45 * sr)
        keys = chords[1 if n in [1, 2] else 2 if n >= 10 else 0]
        tail = src[ix : ix + round(0.44 * sr)]
        tail += synth(keys, len(tail))
        tail[:1500] += rng.normal(0, 0.035, (1500, 2)) * np.exp(
            -np.arange(1500)[:, None] / 420
        )
    intro = np.zeros((sr * 4, 2))
    for pos, k, n in [(0, "A", 2), (2, "A", 2), (4, "A", 2.5), (6.5, "B", 1.5)]:
        ix = round(pos * 0.5 * sr)
        count = round(n * 0.5 * sr)
        start = round(cfg["cut_start_seconds"][k] * sr)
        intro[ix : ix + count] = src[start + (np.arange(count) * 0.9).astype(int)]
    for ix in range(0, 4 * sr, sr // 2):
        t = np.arange(sr // 2) / sr
        intro[ix : ix + len(t)] += (
            0.39
            * (
                np.sin(2 * np.pi * (52 * t + 1.3 * (1 - np.exp(-t / 0.014))))
                * np.exp(-9 * t)
            )[:, None]
        )
    sf.write(folder / "opening.wav", intro, sr)
    sf.write(folder / "source.wav", src, sr)
