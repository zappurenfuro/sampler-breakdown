"""Verify the rendered video and create a contact sheet from the encoded frames."""

import hashlib, json, math, subprocess, sys, zipfile
from pathlib import Path
import numpy as np
from PIL import Image
import soundfile as sf


def require(test, message):
    if not test:
        raise ValueError(message)


def check_video(root, video, compact, tagged):
    p = root / "Video project"
    cfg = json.loads((p / "settings.json").read_text(encoding="utf8"))
    beat = 60 / cfg["bpm"]
    dur = (72 if compact else 142) * beat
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
        for i in (
            [
                1.5,
                8,
                11.3,
                12.9,
                16.6,
                20.3,
                21.5,
                23,
                26,
                29,
                34,
                37,
                41,
                45,
                49,
                53,
                57,
                62,
                63.3,
                68,
            ]
            if compact
            else [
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
        )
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
    sheet.save(root / ("Review.jpg" if tagged else "Review Clean.jpg"), quality=96)
    last = pics[indexes[-1]]
    if tagged:
        require(last[115:165].max() > 155, "Missing end credit")
        if compact:
            require(last[:100].std() < 5, "Expected a plain credit screen")
    else:
        require(last[:100].std() > 20, "Expected the sleeve in the clean ending")
    if compact:
        require(pics[-1].max() < 45, "Ending did not fade out")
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
    for pos in (
        [0, 4, 12, 16, 20, 24, 28, 32, 36, 40, 48, 56, 63, 68]
        if compact
        else [0, 8, 26, 62, 78, 110, 125, 135]
    ):
        sl = slice(round(pos * beat * rate), round((pos + 3) * beat * rate))
        require(
            np.corrcoef(audio[sl, 0], mix[sl, 0])[0, 1] > 0.94,
            "Audio mismatch at beat " + str(pos),
        )
    return hashlib.sha256(
        subprocess.check_output(
            [
                "ffmpeg",
                "-v",
                "error",
                "-i",
                video,
                "-map",
                "0:a",
                "-c",
                "copy",
                "-f",
                "adts",
                "pipe:1",
            ]
        )
    ).hexdigest()


def verify(root):
    p = root / "Video project"
    cfg = json.loads((p / "settings.json").read_text(encoding="utf8"))
    beat = 60 / cfg["bpm"]
    compact = (p / "instrumental.wav").is_file()
    dur = (72 if compact else 142) * beat
    if compact:
        hashes = [
            check_video(
                root, root / f"Shook Ones Pt II - {name}.mp4", True, name == "Credit"
            )
            for name in ("Clean", "Credit")
        ]
        require(hashes[0] == hashes[1], "Endings have different audio")
        midi = ["Piano", "Bass", "Break", "Strings"]
        tracks = ["Piano", "Strings", "Snare", "Hat"]
        start = 40
    else:
        hashes = [check_video(root, root / "Sampler.mp4", False, True)]
        midi = ["Horns"]
        tracks = ["Horns", "Hi-hat", "Clap"]
        start = 110
    with zipfile.ZipFile(root / "Sampler Project.zip") as z:
        require(z.testzip() is None, "ZIP integrity failure")
        for name in midi:
            require(
                f"Sampler Project/Sampler/{name}.mid" in z.namelist(),
                f"Missing {name} MIDI",
            )
    for k in [*tracks, "Kick", "Bass", "Preview"]:
        info = sf.info(root / "Four-bar loop" / (k + ".wav"))
        require(
            info.samplerate == 48000
            and info.frames
            == round((start + 16) * beat * 48000) - round(start * beat * 48000),
            "Stem length mismatch",
        )
    summary = {
        "frames": math.ceil(dur * 30),
        "duration": dur,
        "mix_sha256": hashlib.sha256((p / "mix.wav").read_bytes()).hexdigest(),
        "credit": cfg["credit"],
        "audio_sha256": hashes[0],
        "versions": len(hashes),
    }
    if compact:
        from compare import metrics, phrase

        wav = p / "mix.wav"
        summary["rebuilt_vs_instrumental"] = metrics(
            phrase(wav, 48 * beat, 8 * beat), phrase(wav, 56 * beat, 8 * beat)
        )
    (root / "Checks.json").write_text(json.dumps(summary, indent=2), encoding="utf8")
    print(summary)


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
