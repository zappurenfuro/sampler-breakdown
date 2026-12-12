"""Set up a self-contained sampler project and render it outside this checkout."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

import numpy as np
from PIL import Image
import soundfile as sf

HERE = Path(__file__).resolve().parent
ASSETS = HERE.parent / "assets"
URL = "https://video.twimg.com/amplify_video/2131542619528556545/vid/avc1/1080x1350/_7QlKpADzP-n_f1e.mp4?tag=29"
SHA = "0efed6c19fe756ed665676e9b83e577cfce9df020ffe3907f31a8666f6218401"
SR = 48000
SOURCES = ("source.wav", "opening.wav", "covera.png", "coverb.png")
CODE = ("mix.py", "film.py", "rebuild.py", "requirements.txt")
FONTS = ("G520.ttf", "G700.ttf", "mono.ttf", "Space-OFL.txt", "IBM-Plex-Mono-OFL.txt")


def run(*args):
    subprocess.run(args, check=True)


def extract(folder, clip):
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        if clip is None:
            clip = tmp / "reference.mp4"
            curl = shutil.which("curl.exe") or shutil.which("curl")
            if not curl:
                raise SystemExit("Install curl or pass --clip or --inputs.")
            print("Fetching the reference from video.twimg.com...", flush=True)
            try:
                run(
                    curl,
                    "-q",
                    "-fsSL",
                    "--proto",
                    "=https",
                    "--max-time",
                    "60",
                    "--max-filesize",
                    "16000000",
                    "-o",
                    clip,
                    URL,
                )
            except subprocess.CalledProcessError:
                raise SystemExit(
                    "Reference unavailable. Use --clip with the original MP4 or --inputs with local project assets."
                )
        if hashlib.sha256(clip.read_bytes()).hexdigest() != SHA:
            raise SystemExit(
                "This is not the reference encode. Its crop and cue points may differ. Supply the four extracted assets with --inputs."
            )
        ff = ["ffmpeg", "-nostdin", "-v", "error", "-y"]
        run(*ff, "-i", clip, "-t", "12", "-ar", str(SR), tmp / "input.wav")
        x, rate = sf.read(tmp / "input.wav", dtype="int16")
        assert rate == SR and x.shape == (12 * SR, 2)
        beat = SR * 60 / 122.88
        start = round(3.910 * SR)
        sf.write(folder / "opening.wav", x[: round(8 * beat)], SR)
        sf.write(folder / "source.wav", x[start : start + round(12 * beat)], SR)
        for tag, sec in [("a", 2), ("b", 6)]:
            run(*ff, "-ss", str(sec), "-i", clip, "-frames:v", "1", tmp / "still.png")
            with Image.open(tmp / "still.png") as im:
                im.crop((206, 419, 639, 852)).save(folder / f"cover{tag}.png")


def check(cfg):
    if not 75 <= cfg["bpm"] <= 160 or not 0.5 <= cfg["speed"] <= 1:
        raise SystemExit("Use 75–160 BPM and a speed between 0.5 and 1.")
    if len(cfg["bass_hz"]) != 3 or not all(20 <= f <= 160 for f in cfg["bass_hz"]):
        raise SystemExit("Supply three bass frequencies between 20 and 160 Hz.")
    if not all(
        isinstance(cfg[k], str) and cfg[k].strip()
        for k in (
            "title",
            "artist",
            "sample_title",
            "sample_artist",
            "source_range",
            "instrument",
            "credit",
        )
    ):
        raise SystemExit("Missing project label or credit.")
    for k in ("Horns", "Bass", "Kick", "Clap", "Hi-hat"):
        if not -100 <= cfg["track_gain_db"][k] <= 12:
            raise SystemExit("Track gain out of range.")
    beat = 60 / cfg["bpm"]
    spans = sorted(
        (cfg["cut_start_seconds"][k], n * beat * cfg["speed"])
        for k, n in zip("ABC", [2.5, 1.5, 1])
    )
    last = 0
    for pos, d in spans:
        if pos < last - 1e-8 or pos + d > 12 * beat + 1e-8:
            raise SystemExit(
                "Choose three non-overlapping windows inside the 12-beat source."
            )
        last = pos + d


def export(root, folder, cfg, preview, compact=False):
    def call(script, *extra):
        run(sys.executable, folder / script, *extra)

    call("mix.py")
    call("film.py")
    if compact:
        from shook_ones.prepare import MEDIA, CODE as PRESET_CODE

        files = (*MEDIA, *PRESET_CODE, "requirements.txt")
        sheet = "proof.jpg"
        notes_file = "shook-ones.txt"
    else:
        files = (*SOURCES, *CODE)
        sheet = "sheet.jpg"
        notes_file = "project.txt"
    shutil.copyfile(folder / sheet, root / "Storyboard.jpg")
    notes = (ASSETS / notes_file).read_text(encoding="utf8").format(**cfg)
    (root / "Read me.txt").write_text(notes, encoding="utf8")
    with zipfile.ZipFile(
        root / "Sampler Project.zip", "w", compression=zipfile.ZIP_DEFLATED
    ) as archive:
        items = [
            root / "Read me.txt",
            *[folder / f for f in (*files, *FONTS, "settings.json")],
        ]
        for sub in ["Sampler", "Four-bar loop"]:
            items.extend(sorted((root / sub).glob("*")))
        for f in items:
            archive.write(f, Path("Sampler Project") / f.relative_to(root))
    if not preview:
        if compact:
            call("render.py", "--mixed")
        else:
            call("film.py", "render")
        run(sys.executable, HERE / "verify.py", root)
    print("Saved", root, flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--out", required=True, type=Path, help="A new or empty output directory"
    )
    ap.add_argument(
        "--preset",
        choices=["one-more-time", "shook-ones"],
        default="one-more-time",
        help="Select the arrangement. Shook Ones uses local media.",
    )
    group = ap.add_mutually_exclusive_group()
    group.add_argument(
        "--clip", type=Path, help="Local copy of the original 1080×1350 reference video"
    )
    group.add_argument(
        "--inputs",
        type=Path,
        help="Prepared Video project or aligned media directory for this preset",
    )
    group.add_argument(
        "--demo",
        action="store_true",
        help="Generate an original synthetic test without a network connection",
    )
    ap.add_argument("--credit", help="Override just the closing handle")
    ap.add_argument(
        "--preview",
        action="store_true",
        help="Make the audio, storyboard and ZIP without the MP4",
    )
    args = ap.parse_args()
    root = args.out.resolve()
    if root == HERE.parent or HERE.parent in root.parents:
        raise SystemExit("Use a destination outside the skill directory.")
    if root.exists() and (not root.is_dir() or any(root.iterdir())):
        raise SystemExit(
            "Output is not empty. Choose a new folder so existing work stays intact."
        )
    if not args.preview and not all(shutil.which(k) for k in ("ffmpeg", "ffprobe")):
        raise SystemExit("Install FFmpeg and FFprobe and add them to PATH.")
    if args.preset == "shook-ones":
        if args.clip or args.demo:
            ap.error("--clip and --demo apply only to one-more-time")
        from shook_ones.prepare import prepare

        with tempfile.TemporaryDirectory() as temp:
            stage = Path(temp)
            cfg = prepare(
                args.inputs or ASSETS / "local" / "shook-ones", stage, args.credit
            )
            folder = root / "Video project"
            shutil.copytree(stage, folder)
        for name in FONTS:
            shutil.copyfile(ASSETS / name, folder / name)
        shutil.copyfile(HERE / "requirements.txt", folder / "requirements.txt")
        (folder / "settings.json").write_text(
            json.dumps(cfg, indent=2, ensure_ascii=False) + "\n", encoding="utf8"
        )
        export(root, folder, cfg, args.preview, compact=True)
        return
    cfg = json.loads(
        ((args.inputs or HERE) / "settings.json").read_text(encoding="utf-8-sig")
    )
    folder = root / "Video project"
    folder.mkdir(parents=True)
    for f in CODE:
        shutil.copyfile(HERE / f, folder / f)
    for f in FONTS:
        shutil.copyfile(ASSETS / f, folder / f)
    if args.demo:
        from demo import generate

        generate(folder, cfg)
    elif args.inputs or (
        args.clip is None and all((ASSETS / "local" / f).is_file() for f in SOURCES)
    ):
        local = args.inputs or ASSETS / "local"
        for f in SOURCES:
            shutil.copyfile(local / f, folder / f)
    else:
        extract(folder, args.clip)
    if args.credit is not None:
        cfg["credit"] = args.credit
    check(cfg)
    (folder / "settings.json").write_text(
        json.dumps(cfg, indent=2, ensure_ascii=False) + "\n", encoding="utf8"
    )
    export(root, folder, cfg, args.preview)


if __name__ == "__main__":
    main()
