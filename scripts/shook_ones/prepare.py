"""Prepare the 94 BPM edit from saved project data or aligned source files."""

from pathlib import Path
import json
import shutil

import soundfile as sf
from PIL import Image

HERE = Path(__file__).resolve().parent
SR = 48000
# Each row gives the source file, in-point in seconds, and length in beats.
CUTS = {
    "opening.wav": ("inst.wav", 18.172, 4),
    "instrumental.wav": ("inst.wav", 28.385, 16),
    "intro_hits.wav": ("inst.wav", 0.310, 2),
    "jessica.wav": ("jessica.wav", 0.28, 8),
    "dirty.wav": ("dirty.wav", 5.558, 6.8),
    "quincy.wav": ("strings.wav", 15.35, 10),
}
COVERS = tuple(f"cover{i}.png" for i in range(4))
MEDIA = (*CUTS, *COVERS)
CODE = ("mix.py", "film.py", "render.py")


def samples(beats):
    return round(beats * 60 / 94 * SR)


def prepare(source, folder, credit):
    raw = not (source / "instrumental.wav").exists() and (source / "inst.wav").is_file()
    needed = [row[0] for row in CUTS.values()] if raw else list(CUTS)
    missing = [
        name
        for name in dict.fromkeys([*needed, *COVERS])
        if not (source / name).is_file()
    ]
    if missing:
        raise SystemExit(
            "Shook Ones requires local media. Pass --inputs with the revised Video project directory or aligned sources. See references/shook-ones.md. Missing: "
            + ", ".join(missing)
        )
    settings = source / "settings.json"
    cfg = json.loads(
        (
            settings if settings.is_file() and not raw else HERE / "settings.json"
        ).read_text(encoding="utf-8-sig")
    )
    if credit is not None:
        cfg["credit"] = credit
    if (
        not isinstance(cfg["credit"], str)
        or not cfg["credit"].strip()
        or not cfg["credit"].isprintable()
    ):
        raise SystemExit("Supply a visible one-line credit.")
    if cfg["bpm"] != 94:
        raise SystemExit(
            "The fixed cue points use 94 BPM. Retiming requires editing the arrangement."
        )
    a, b = cfg["rates"]
    if not (
        0.2 <= b <= a <= 1
        and 0 <= cfg["piano_start"] <= (8 - 4 * a) * 60 / 94
        and 0.5 <= cfg["string_speed"] <= 1.5
        and 0 <= cfg["string_start"] <= (10 - 4 * cfg["string_speed"]) * 60 / 94
        and 0.5 <= cfg["drum_speed"] <= 1.5
    ):
        raise SystemExit("Sample window or playback rate outside the preset range.")
    for name in ("Piano", "Bass", "Kick", "Snare", "Hat", "Strings"):
        if not -100 <= cfg["gain_db"][name] <= 12:
            raise SystemExit(f"Invalid gain for {name}")
    for name, (src, sec, beats) in CUTS.items():
        path = source / (src if raw else name)
        info = sf.info(path)
        start = round(sec * SR) if raw else 0
        length = samples(beats)
        if info.samplerate != SR or info.channels != 2 or info.frames < start + length:
            raise SystemExit(
                f"{path} needs 48 kHz stereo audio through {(start + length) / SR:.5f} s."
            )
        if not raw and info.frames == length:
            shutil.copyfile(path, folder / name)
        else:
            x, _ = sf.read(path, start=start, frames=length)
            sf.write(folder / name, x, SR, subtype="PCM_24")
    for name in COVERS:
        with Image.open(source / name) as image:
            if image.width != image.height or image.format != "PNG":
                raise SystemExit(f"Use a square PNG for {name}")
            image.verify()
        shutil.copyfile(source / name, folder / name)
    for name in CODE:
        shutil.copyfile(HERE / name, folder / name)
    return cfg
