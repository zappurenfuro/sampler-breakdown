# Adapt a breakdown

## Build a concise sequence

Use the [short preset](shook-ones.md) as the editing model for new songs. The time it takes to show each transformation matters more than matching its exact duration. For a simpler loop, use fewer steps. For several sources, let each play once and move its cut directly into the beat. Save the extended playback for the finish.

Work in a separate copy. Map each sound to its real source. Check credits and production interviews, then verify the audible match. Write a scene map in beats and use it consistently for the mix, moving waveforms, pad hits, MIDI, stem bounds, credit transition and verification. Change the records, sleeve order, source offsets and track-specific processing. Do not carry over a 94 BPM grid, bass pitch, sample rates or string layer that do not fit the new recording.

## Match the sound before rendering

1. Align the same musical phrase from the rebuild and target at their first attacks. Match instrumentation, including whether the strings or vocals are present. Compare several attacks across the phrase to catch drift.
2. Compare the piano or lead sample at more than one plausible speed. Check its first transient, note lengths, harmonics and pitch against the reference. Audition the low end separately. A steady low layer can sit under changing notes.
3. Check the kick pickup, snare attack and tail, hat timing, velocity and room sound. Keep the human timing that is audible. Add texture only when the target supports it. Identify any hits borrowed from the record.
4. Use the helper below on aligned 48 kHz WAVs. It reports the RMS difference, average spectral band difference and average envelope correlation. Offsets and duration are seconds. The optional mono listening file matches levels and plays the reconstruction first. Use a new filename.
5. Listen at equal volume, fix the clearest discrepancy and compare again. Check headphones and a mono fold-down. A better score alone cannot establish fidelity. If the original is unavailable, say which comparison could not be made.

```sh
python scripts/compare.py rebuilt.wav reference.wav --start 0 --reference-start 0 --duration 4 --listen audition.wav
```

Hand off to a matching downbeat of the record when appropriate. Check for a level jump, doubled attack or gap. Keep any master excerpt separate from the exported reconstruction stems. When making two editions, encode audio once, render the shared section once, then branch into clean and credited endings. See `scripts/shook_ones/render.py`. Compare audio hashes and inspect both final fades after encoding.

## Use the three-cut template for One More Time

### Find the musical relationship

Start with the target passage and the recording it samples. If the user gives a link, check the actual media and credit the source. If the song alone is known, research the sample relationship before claiming it. Use authorized recordings, identify the audible phrase and audition it alongside the target. Report unavailable media specifically. This renderer does not identify songs or separate stems.

Locate sharp attacks and repeated harmonic changes. To match an isolated hit to a passage, resample to the same rate, sum to mono and test normalized cross-correlation at plausible playback speeds. Listen around candidate matches, especially where several notes repeat. Compare two or more attacks against the grid. A slice offset is measured from the start of the extracted source, not the full recording.

### Prepare a data folder

Use `--demo --preview` to create a complete example, or copy `scripts/settings.json` into a new data directory. Use the following five files with `--inputs DIR`.

| File | Contents |
| --- | --- |
| opening.wav | 48 kHz stereo target excerpt, at least 8 beats |
| source.wav | 48 kHz stereo source excerpt, at least 12 beats |
| covera.png | square target sleeve |
| coverb.png | square source sleeve |
| settings.json | labels, timing, gains, tuning and closing credit |

Use FFmpeg to trim at measured positions and convert with `-ar 48000 -ac 2 -c:a pcm_s16le`. The renderer reads just the required lengths. Trim before packaging because the input files go into the editable ZIP. Use square PNGs around 500 pixels or larger. The bundled fonts cover Latin script. Check other scripts for missing glyphs.

Update title, artist, sample_title, sample_artist, source_range, source_note, instrument and credit. Use a short instrument label. Replace the preset source note with the actual provenance. For a new artist's project use the requested creator handle. Keep the internal track key Horns for the sample bus. Set bass_hz to the first chord, alternate chord and reply fundamentals. Set levels in dB.

### Timing

The current template uses 4/4, 75–160 BPM and 0.5–1.0 playback speed. One beat is 60 / bpm seconds. Use non-overlapping cut windows within the 12-beat passage. Their lengths in the original source are 2.5, 1.5 and 1 beats respectively multiplied by beat duration and speed. Start just before the transient. Avoid cutting off its attack.

| Pad | MIDI note | Source offset in preset | Use |
| --- | --- | --- | --- |
| A | 36 | 2.872 s | two 2-beat hits and a 2.5-beat hit |
| B | 38 | 0.862 s | 1.5-beat answer in each half |
| C | 40 | 4.695 s | six hits and a half-beat pickup |

The source markers, sample pads, envelopes, project WAVs and MIDI follow the same timing. Try a preview first. Listen for clicks, bass clashes and the difference between the two B placements. Check the labels at phone size.

For a different hook structure, work on a copy of the skill. In scripts/mix.py change the pattern arrays, note gates and demonstrations. Update the corresponding annotations, animated shift and bar views in scripts/film.py. Keep the musical map in beats and convert to samples by rounding each absolute position. If the scene lengths change, update the hard-coded beat windows in both scripts, credits, stem extraction, guide and scripts/verify.py together. Rerender and review the output. The three-pad template alone will not transcribe an arbitrary track.
