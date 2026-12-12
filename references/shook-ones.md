# Shook Ones, Pt. II

Run from the skill root after installing the dependencies in SKILL.md.

```sh
python scripts/build.py --preset shook-ones --inputs "/path/to/Video project" --out ../shook
```

The local installation can hold prepared media in `assets/local/shook-ones/`. Omit `--inputs` to use it. The public repository contains the code, preset settings and fonts. Recordings and album art stay local. Use excerpts and artwork you have permission to use.

## Inputs

The simplest input is the **Video project** directory from the revised 46-second ZIP. A prepared folder needs the six excerpt files below and `cover0.png` through `cover3.png`. It may include `settings.json`. The older 73-second version lacks several of these excerpts.

Alternatively supply four aligned 48 kHz stereo WAVs and the same four square PNGs. The builder detects `inst.wav` and cuts the excerpts automatically. Use a separate folder for these longer sources. Offsets are relative to these files, not necessarily to an album master.

| Source | In-point (s) | Beats | Prepared file |
| --- | ---: | ---: | --- |
| inst.wav | 0.310 | 2 | intro_hits.wav |
| inst.wav | 18.172 | 4 | opening.wav |
| inst.wav | 28.385 | 16 | instrumental.wav |
| jessica.wav | 0.280 | 8 | jessica.wav |
| dirty.wav | 5.558 | 6.8 | dirty.wav |
| strings.wav | 15.350 | 10 | quincy.wav |

The sleeves follow this order. Recording links identify the sources.

0. [Mobb Deep, Shook Ones, Pt. II instrumental](https://www.youtube.com/watch?v=Aeyx5aa7kLg). Align the first hat near 0.33 s.
1. [Herbie Hancock, Jessica](https://www.youtube.com/watch?v=NKGLsLd4jIY). The piano cut starts at 3.139 s in the longer file.
2. [Daly-Wilson Big Band, Dirty Feet](https://www.youtube.com/watch?v=euq550VJDXY). Use the drum loop with the snare near 8.46 s.
3. [Quincy Jones, Kitty with the Bent Frame](https://www.youtube.com/watch?v=kuqR6EuvPhI). The strings file begins about a minute into the recording. Align the sampled swell at 15.675 s in that file.

Audition these landmarks before trusting an alternate transfer. If media are missing, look for a saved project or authorized source files and identify the exact files still needed. Never substitute a different recording silently.

## Arrangement

The beat map is in `scripts/shook_ones/mix.py`. The opening lasts four beats. Jessica starts at beat 4. A and B at beats 12 and 16 play the same cut at 59.315% and 45.205%. Beat 20 shows a filtered piano note. Dirty Feet enters at 24 and the kit at 28. The strings enter at 32 and join the drums at 36. The rebuilt beat runs from 40 to 56, with strings dropping out halfway through. The instrumental closes the last four bars.

The rebuild blends the three sources with short drum and texture layers from the instrumental. It also uses the record to guide piano EQ. These are reconstruction choices. See [Havoc's interview](https://songexploder.net/transcripts/mobb-deep-transcript.pdf) for the production background.

Both cuts use one AAC encode. The clean cut stays on the spinning record. The credit cut moves into the sampler screen and fades the handle. The ZIP includes the renderer, six stems, a four-bar preview, nine pads and four MIDI files. Run `render.py` from a trusted generated Video project to rebuild after editing.

For a level-matched listen to the rebuilt and original two-bar phrases, run inside the skill root with the output path above.

```sh
python scripts/compare.py "../shook/Video project/mix.wav" "../shook/Video project/mix.wav" --start 30.638298 --reference-start 35.744681 --duration 5.106383 --listen ../comparison.wav
```
