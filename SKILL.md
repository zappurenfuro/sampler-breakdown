---
name: sampler-breakdown
description: Make or revise a short music sample breakdown with synced waveforms, illuminated pads, a reference-matched beat, extended endings and an editable project. Includes Shook Ones, Pt. II and One More Time presets.
---

# Sampler breakdown

## Choose the arrangement

- For **Shook Ones, Pt. II**, the shorter approved edit or a recreation of the latest breakdown, use `--preset shook-ones`. See [inputs and cue points](references/shook-ones.md). This produces two 46-second cuts at 94 BPM.
- For **One More Time**, the original three-cut demonstration or an existing project with `source.wav`, keep the original 69-second arrangement with its credited ending. Use `--preset one-more-time`, also the CLI default.
- For **another song**, use the concise approach below and read [adapting the arrangement](references/adapt.md). Start from a copy of the closer arrangement. The presets do not transcribe arbitrary recordings.

## Keep the edit direct

Open on a recognizable bar. Play each source once, highlight the part being sampled and show it landing on the pad. Make each new pass demonstrate a change the listener can hear. When two pitches form the riff, let the two pads play the phrase once. Skip separate dry, combined and recap passes if they repeat that idea.

Use real audio envelopes, consistent cut colors and a shared playhead. Prefer the sleeve, names, active pads and essential measurements over explanatory captions. Give the finished beat time to play. For new adaptations, default to a clean fade and a separate simple `@zappu.ren` end credit over the same extended audio unless the user gives a different brief.

Compare the rebuilt beat with the same bars of the original before rendering. Check the bass under the changing notes, drum pickups and decay, piano or sample attack, timing and texture. Listen at matched volume, adjust and compare again. When an authorized excerpt is available, let the reconstruction hand off to the original on a downbeat and label the switch. Describe borrowed hits or other record layers accurately. Keep a reconstruction-only ending when the reference is unavailable or the user wants the beat built entirely from source samples.

## Run

Use Python 3.13 in a virtual environment with FFmpeg including libx264 and FFprobe on PATH. Resolve paths from this file. Use a new or empty output folder outside the skill. For the short preset run

```sh
python -m pip install -r "<skill>/scripts/requirements.txt"
python "<skill>/scripts/build.py" --preset shook-ones --out "<work>/render"
```

- Add `--inputs "path/to/Video project"` for local media. Only use data files from external projects. Use the skill's own code.
- Add `--credit "@handle"` to override the credit. Use `--preview` to generate audio, a storyboard and an editable ZIP before a full render.
- For One More Time, four saved files in `assets/local/` take priority over the public reference. Otherwise the builder uses curl and verifies the original encode before extraction. If unavailable, use `--clip ORIGINAL.mp4` with that encode or `--inputs DIR` with the four files and settings. The `--demo` option runs the synthetic One More Time test arrangement offline. Keep demo media separate from real song requests.

## Review and deliver

Inspect `Storyboard.jpg`, listen to `Video project/mix.wav` and check the source cuts, pad landings, drum timing and handoff. Wait for encoding and verification. Inspect `Review.jpg`, `Review Clean.jpg` when present and `Checks.json`. Rerun checks with `python "<skill>/scripts/verify.py" "<work>/render"`. For a preview, return the storyboard and project ZIP. For final delivery return the requested MP4s and `Sampler Project.zip`. Keep intermediate files private. Publish externally only on request.
