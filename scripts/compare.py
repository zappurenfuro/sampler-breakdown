"""Compare two aligned musical phrases, optionally cut from the same WAV."""

import argparse
import json
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import stft

SR = 48000


def phrase(path, start, duration):
    frames = round(duration * SR)
    if start < 0 or frames < 8192:
        raise ValueError("Use nonnegative offsets and at least 0.18 seconds of audio.")
    x, rate = sf.read(path, start=round(start * SR), frames=frames, always_2d=True)
    if rate != SR or len(x) != frames:
        raise ValueError(
            f"Need {duration:g} s of 48 kHz audio at {start:g} s in {path}"
        )
    y = x.mean(axis=1)
    if not np.isfinite(y).all() or np.std(y) < 1e-6:
        raise ValueError(f"Silent or invalid phrase in {path}")
    return y


def power(x):
    f, _, z = stft(x, SR, nperseg=4096, noverlap=3616)
    edges = 27.5 * 2.0 ** (np.arange(29) / 3)
    return np.stack(
        [
            np.sum(abs(z[(f >= lo) & (f < hi)]) ** 2, axis=0)
            for lo, hi in zip(edges, edges[1:])
            if np.any((f >= lo) & (f < hi))
        ]
    )


def metrics(x, ref):
    def db(p):
        return 10 * np.log10(1e-9 + p)

    a, b = power(x), power(ref)
    corr = [
        np.corrcoef(np.sqrt(u), np.sqrt(v))[0, 1]
        for u, v in zip(a, b)
        if min(np.std(u), np.std(v)) > 1e-8
    ]
    return {
        "rms_delta_db": round(float(db(np.mean(x * x)) - db(np.mean(ref * ref))), 3),
        "mean_absolute_band_delta_db": round(
            float(np.mean(abs(db(a.mean(1)) - db(b.mean(1))))), 3
        ),
        "mean_envelope_correlation": round(float(np.mean(corr)), 3) if corr else None,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("rebuild", type=Path)
    p.add_argument("reference", type=Path)
    p.add_argument("--start", type=float, default=0)
    p.add_argument("--reference-start", type=float, default=0)
    p.add_argument("--duration", type=float, required=True)
    p.add_argument(
        "--listen", type=Path, help="Save a level-matched mono WAV, rebuild first"
    )
    a = p.parse_args()
    x = phrase(a.rebuild, a.start, a.duration)
    y = phrase(a.reference, a.reference_start, a.duration)
    print(json.dumps(metrics(x, y), indent=2))
    if a.listen:
        x = x / np.std(x)
        y = y / np.std(y)
        for z in (x, y):
            z[:120] *= np.linspace(0, 1, 120)
            z[-120:] *= np.linspace(1, 0, 120)
        ab = np.concatenate((x, y))
        with a.listen.open("xb") as target:
            sf.write(
                target, ab * 0.95 / np.max(abs(ab)), SR, format="WAV", subtype="PCM_24"
            )


if __name__ == "__main__":
    main()
