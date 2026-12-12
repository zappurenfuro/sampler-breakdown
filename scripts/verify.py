"""Verify the rendered video and create a contact sheet from the encoded frames."""

import hashlib, json, math, subprocess, sys, zipfile
from pathlib import Path
import numpy as np
from PIL import Image
import soundfile as sf


def require(test, message):
    if not test:
        raise ValueError(message)


def verify(root):
    video = root / "Sampler.mp4"
    p = root / "Video project"
    cfg = json.loads((p / "settings.json").read_text(encoding="utf8"))
    beat = 60 / cfg["bpm"]
    dur = 142 * beat
    data = json.loads(
        subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_streams", "-of", "json", video]
        )
    )
    v, a = [
        next(x for x in data["streams"] if x["codec_type"] == k)
        for k in ("video", "audio")
    ]
    require(
        (v["width"], v["height"], v["codec_name"], v["r_frame_rate"])
        == (1080, 1350, "h264", "30/1"),
        "Video format mismatch",
    )
    require(
        a["codec_name"] == "aac"
        and int(a["sample_rate"]) == 48000
        and a["channels"] == 2,
        "Audio format mismatch",
    )
    for s in [a, v]:
        require(
            abs(float(s["duration"]) - dur) < 0.034
            and abs(float(s["start_time"])) < 0.002,
            "Timing mismatch",
        )
    frames = math.ceil(dur * 30)
    require(int(v["nb_frames"]) == frames, "Frame count mismatch")
    indexes = [
        round(i * beat * 30)
        for i in [
            3,
            12,
            19.1,
            21,
            24,
            27,
            36,
            45,
            47.8,
            52,
            60,
            72,
            83,
            88,
            102,
            113,
            125,
            130,
            133,
            138,
        ]
    ]
    buf = subprocess.check_output(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-xerror",
            "-i",
            video,
            "-an",
            "-vf",
            "scale=224:280",
            "-pix_fmt",
            "rgb24",
            "-f",
            "rawvideo",
            "pipe:1",
        ]
    )
    require(len(buf) == frames * 224 * 280 * 3, "Incomplete video decode")
    pics = np.frombuffer(buf, np.uint8).reshape(frames, 280, 224, 3)
    sheet = Image.new("RGB", (896, 1400))
    for i, n in enumerate(indexes):
        sheet.paste(Image.fromarray(pics[n]), (224 * (i % 4), 280 * (i // 4)))
    sheet.save(root / "Review.jpg", quality=96)
    require(pics[indexes[-1], 115:165].max() > 155, "Missing end credit")
    audio = np.frombuffer(
        subprocess.check_output(
            ["ffmpeg", "-v", "error", "-i", video, "-vn", "-f", "f32le", "pipe:1"]
        ),
        np.float32,
    ).reshape(-1, 2)
    mix, rate = sf.read(p / "mix.wav", dtype="float32")
    require(
        rate == 48000 and abs(len(audio) - len(mix)) < 1100,
        "Encoded audio length mismatch",
    )
    for pos in [0, 8, 26, 62, 78, 110, 125, 135]:
        sl = slice(round(pos * beat * rate), round((pos + 3) * beat * rate))
        require(
            np.corrcoef(audio[sl, 0], mix[sl, 0])[0, 1] > 0.94,
            "Audio mismatch at beat " + str(pos),
        )
    with zipfile.ZipFile(root / "Sampler Project.zip") as z:
        require(z.testzip() is None, "ZIP integrity failure")
        require("Sampler Project/Sampler/Horns.mid" in z.namelist(), "Missing MIDI")
    for k in ["Horns", "Kick", "Hi-hat", "Clap", "Bass", "Preview"]:
        info = sf.info(root / "Four-bar loop" / (k + ".wav"))
        require(
            info.frames == round(126 * beat * rate) - round(110 * beat * rate),
            "Stem length mismatch",
        )
    summary = {
        "frames": frames,
        "duration": dur,
        "mix_sha256": hashlib.sha256((p / "mix.wav").read_bytes()).hexdigest(),
        "credit": cfg["credit"],
    }
    (root / "Checks.json").write_text(json.dumps(summary, indent=2), encoding="utf8")
    print(summary)


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
