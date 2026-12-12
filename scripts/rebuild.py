from pathlib import Path
import subprocess, sys, shutil, os

os.chdir(Path(__file__).resolve().parent)
if not shutil.which("ffmpeg"):
    raise SystemExit("Install FFmpeg with libx264 and add it to PATH first.")
subprocess.run([sys.executable, "mix.py"], check=True)
subprocess.run([sys.executable, "film.py", "render"], check=True)
