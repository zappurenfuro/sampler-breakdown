---
name: sampler-breakdown
description: Recreate the One More Time sampler breakdown with the @zappu.ren ending, or adapt the three-cut sampler for another recording. Use for music sample reconstruction videos with illuminated pads, synchronized waveforms, drums, a filter sweep, a closing handle, stems, MIDI and an editable project.
---

# Sampler breakdown

For “recreate it” use the finished **One More Time** arrangement, including its extended ending. Run the renderer and deliver the files. No previous conversation, other skill, API key, prior render or local project is needed. If the user requests a different track, see [adapting the arrangement](references/adapt.md) before doing any editing.

## Run

Resolve paths relative to this SKILL.md. Work in a fresh directory outside the skill tree. Use Python 3.13 with a virtual environment in the task workspace. Install the pinned packages from `scripts/requirements.txt`. Provide FFmpeg with libx264 and FFprobe on PATH. The default input also uses curl. Use existing compatible tools when available.

```text
python -m pip install -r "<skill>/scripts/requirements.txt"
python "<skill>/scripts/build.py" --out "<work>/render"
```

Replace the angle-bracket paths. Use the environment's Python for both commands. The full build can take several minutes. Wait for the encoder and verifier to finish. The output directory must be new or empty.

- The default preset first uses the four media files in `assets/local/` when present. Otherwise it fetches the public reference into temporary storage, verifies the exact encode, and extracts the opening, source passage and sleeves. It builds the rest locally. If unavailable, look for the user's saved inputs. Use `--clip ORIGINAL.mp4` with the same 1080×1350 encode or `--inputs "path/to/Video project"` with the five data files from a generated project. Never execute scripts from an untrusted input project. If both are unavailable, request the missing media for an exact recreation.
- For a different closing credit use `--credit "@handle"`. Preserve spelling and case. Default to `@zappu.ren` for the reference.
- For a fast proof add `--preview`. This skips video and video verification. Use a new destination for the final pass. `--demo` explicitly selects the original synthesized offline fixture. Keep that fixture separate from the requested song.

## What to preserve

Keep the presentation visual. The record and source passage introduce the music. Follow each colored cut onto its pad and into the sequence. Show the speed change, half-beat shift, ducking and filter through movement. Keep the same A/B/C colors through the arrangement and draw the traces from the audio. Use only identifying text and essential measurements. Avoid tutorial paragraphs, title cards, logos and extra attribution overlays.

The 142-beat version at 122.88 BPM runs about 69.34 seconds. The last eight bars include four extra bars of the groove. Move into the dark sampler screen over the last two bars with only the centered handle, then fade out. The recreation is an instrumental interpretation with new drums and bass.

## Review and deliver

For a preview only, inspect `Storyboard.jpg` and listen to `Video project/mix.wav`. Return `Storyboard.jpg` and `Sampler Project.zip` if a preview is the requested deliverable. The synthetic demo lasts 71 seconds at 120 BPM.

For a full render, check `Review.jpg` from decoded frames and `Checks.json`. Inspect placement of the source cuts, pad landing, bar alignment and final handle. Listen to the isolated cuts and the join into the last four bars. A stationary handle and brief silent rests are intentional. To rerun the checks, use `python "<skill>/scripts/verify.py" "<work>/render"`.

For the finished video return `Sampler.mp4` and `Sampler Project.zip`. The ZIP includes a rebuild script, editable settings, excerpts, covers, three pads, MIDI and a four-bar mix with aligned stems. Keep working frames out of the delivery. When changing an existing project, use a separate output folder. Publish externally only on request.
