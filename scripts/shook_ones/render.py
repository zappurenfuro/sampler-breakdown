"""Render a common first section and two different endings with identical audio."""

from pathlib import Path
import subprocess, math, sys, tempfile, os, shutil

p = Path(__file__).resolve().parent
os.chdir(p)


def ff(*args):
    subprocess.run(
        ["ffmpeg", "-nostdin", "-loglevel", "error", "-y", *args], check=True
    )


def section(start, stop, tagged, path):
    from film import frame, fps, np

    cmd = [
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
        "-vf",
        "scale=out_color_matrix=bt709,format=yuv420p",
        "-c:v",
        "libx264",
        "-crf",
        "15",
        "-preset",
        "fast",
        "-threads",
        "5",
        "-color_primaries",
        "bt709",
        "-colorspace",
        "bt709",
        "-color_trc",
        "bt709",
        path,
    ]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as enc:
        for i in range(start, stop):
            enc.stdin.write(np.asarray(frame(i / fps, tagged)))
            if i % 250 == 0:
                print("Frame", i, flush=True)
        enc.stdin.close()
        if enc.wait():
            raise RuntimeError("Encoding failed")


def build():
    from mix import B, total

    if not shutil.which("ffmpeg"):
        raise SystemExit("FFmpeg with libx264 is required.")
    fps = 30
    n = math.ceil(total * B * fps)
    switch = math.floor(62.2 * B * fps)
    with tempfile.TemporaryDirectory(dir=p) as temp:
        t = Path(temp)
        ff(
            "-i",
            "mix.wav",
            "-af",
            "volume=-1dB",
            "-c:a",
            "aac",
            "-b:a",
            "256k",
            t / "mix.m4a",
        )
        section(0, switch, False, t / "common.mp4")
        for credit in (False, True):
            name = "Credit" if credit else "Clean"
            section(switch, n, credit, t / "end.mp4")
            (t / "sequence.txt").write_text(
                f"file 'common.mp4'\nduration {switch / fps:.9f}\nfile 'end.mp4'\n",
                encoding="ascii",
            )
            ff(
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                t / "sequence.txt",
                "-i",
                t / "mix.m4a",
                "-map",
                "0:v",
                "-map",
                "1:a",
                "-map_metadata",
                "-1",
                "-c",
                "copy",
                "-movflags",
                "+faststart",
                p.parent / f"Shook Ones Pt II - {name}.mp4",
            )


if __name__ == "__main__":
    if sys.argv[1:] != ["--mixed"]:
        subprocess.run([sys.executable, "mix.py"], check=True)
    build()
