# Sampler Breakdown

A Codex skill by **@zappu.ren** that makes a 4:5 music breakdown. Sample cuts move from source waveforms onto sampler pads. The pads light as the loop plays, and a shared playhead shows how the drums, bass and samples fit together.

![Three frames from the included synthetic demo showing the sample, a half-beat shift and the mix](assets/preview.jpg)

## Use in Codex

Clone this repository into the skills directory. For the default location, run

```sh
git clone https://github.com/zappurenfuro/sampler-breakdown.git "$HOME/.codex/skills/sampler-breakdown"
```

Open a new Codex chat and try either prompt.

> Use $sampler-breakdown to make the short Shook Ones, Pt. II edit from my revised Video project. Give me clean and @zappu.ren versions.

The **Shook Ones** preset runs for 46 seconds. It shows the piano at two speeds, how a note becomes bass, the drum break and strings, then plays the rebuild into the original instrumental. Both endings share the same audio. This preset needs [local media](references/shook-ones.md).

For the original three-cut arrangement, ask

> Use $sampler-breakdown to recreate One More Time with the @zappu.ren ending. Give me the video and editable project.

The preset runs for about 69 seconds at 122.88 BPM. It shows the original recording, the source passage, three cuts played at 92% speed, the half-beat change, drum programming, ducking, a filter sweep and an extended outro.

## Run directly

Use Python 3.13 in a virtual environment. Install FFmpeg with libx264 and FFprobe on PATH. From the repository root, run

```sh
python -m pip install -r scripts/requirements.txt
python scripts/build.py --out ../my-breakdown
```

For Shook Ones, point to the extracted **Video project** folder from the revised project ZIP or [prepare aligned WAVs and sleeves](references/shook-ones.md).

```sh
python scripts/build.py --preset shook-ones --inputs "/path/to/Video project" --out ../shook
```

This produces **Shook Ones Pt II - Clean.mp4**, **Shook Ones Pt II - Credit.mp4** and **Sampler Project.zip** with six stems, nine pads and four MIDI tracks. The check report compares the same two bars of the rebuild and original. Use [the comparison helper](references/adapt.md) to listen to the phrases at matched volume.

Each build needs a new or empty output directory outside the checkout. Rendering uses the CPU and may take several minutes. No API keys are required.

| Option | What it does |
| --- | --- |
| `--preset` | Select `one-more-time` (default) or `shook-ones`. |
| `--demo` | One More Time only. Synthesizes the example shown above, including original sleeves. Runs offline after setup. |
| `--preview` | Builds the storyboard, audio and editable ZIP without encoding video. |
| `--credit "@yourhandle"` | Changes the closing text. |
| `--clip FILE` | One More Time only. Uses a local copy of the same reference encode. |
| `--inputs DIR` | Reads local media for the selected preset. Use the generated Video project directory to repeat a build. |

The default build creates **Sampler.mp4** at 1080 × 1350 and 30 fps, **Sampler Project.zip**, a storyboard, a contact sheet from the encoded video and a JSON check report. The project includes Python source, artwork and excerpts, a four-bar mix, five WAV stems, three one-shots and a MIDI sequence. Map A, B and C to MIDI notes 36, 38 and 40 in gate mode.

See [adapting the arrangement](references/adapt.md) for a different recording. Cut points, tempo, playback speed, bass tuning, gain, credits and track labels are editable. A new song needs its own timing, pitch and sequencing. The short edit is the starting point for new adaptations.

## Reference and media

The Shook Ones preset uses Herbie Hancock, Daly-Wilson Big Band and Quincy Jones samples alongside short drum and texture layers from Mobb Deep’s instrumental. The opening and final four bars use the instrumental itself. See the [source and timing notes](references/shook-ones.md).

The One More Time preset reconstructs the hook using a short passage from Eddie Johns’s *More Spell on You*. It takes its opening, source passage and two sleeve images from [Mahesh’s demonstration](https://x.com/_mnat_/status/2131543256177750305). This is an interpretation with newly synthesized percussion and bass.

The repository does not include those recordings or sleeves. The preset uses curl to retrieve the public MP4 into temporary storage and checks its SHA-256 before extracting the excerpts. If the source changes or becomes unavailable, use a saved project with `--inputs` or try `--demo`. For repeat offline builds, keep the four preset files from Video project in the ignored `assets/local/` folder. Keep third-party media out of Git. The generated ZIP includes the supplied media.

The included fonts are [Space Grotesk](assets/Space-OFL.txt) and [IBM Plex Mono](assets/IBM-Plex-Mono-OFL.txt), distributed under the SIL Open Font License.
