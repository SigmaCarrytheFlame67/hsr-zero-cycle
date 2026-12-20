---
name: hsr-combat-log
description: Transcribe Honkai Star Rail gameplay from a clip, supported video link, or timestamped screenshots into a timestamped HSR zero-cycle website combat log. Use for battle event order, rotation and target extraction, HUD readings, or checking a simulator against footage.
---

# HSR combat log

Treat this as visual transcription. Keep the filmed order independent of any proposed rotation or simulation. Start from the game clock, not the duration of the video. A three-minute clip can show zero AV spent.

## Review the source

- For a local recording or directory of timestamped frames, run `scripts/scan.py` from this skill. Inspect the overview sheets, including frames outside the review queue. Read `evidence.tsv` for candidate changes and image coordinates. A `blue` value in `caption` flags a possible action title at the top center, even when the portrait and damage stay unchanged. Verify the words in the source or HUD sheet. Blue effects can trigger this cue and it can miss dim, red or displaced titles. Replace the candidates in `draft.tsv` with actual observations in a new ledger.
- For a supported hosted clip, use the available video viewer or normal player. Check the source ID, timestamp after each seek, ad state, and any transition to a recommended video. Use the local scanner only if the actual file or frames are already available. Never pass a page URL as a local path. If nothing can show the action, identify the blocked portion and request that recording.
- Establish the party slots and roles. For Chinese footage, consult the [example glossary](references/log-format.md#chinese-hud-examples) after matching the portraits. Look at the action banner, active portrait, pending portraits, targeting reticle, animation, counters, and their changes across adjacent frames. Cover the entire requested interval. Inspect the beginning and end even if the first or last hit lies outside a cinematic. Preserve the player's left-to-right enemy positions and any phase transition.
- Rescan ambiguous windows at higher density. Include a little time before and after the suspected trigger. Check the frame before the number changes, the settled result, and the next action. At a sampling gap, give a time range or group the unresolved events. Do not invent a hit, action type, status, Energy value or crit to fill a gap.

## Local commands

Use Python 3.10+ with NumPy and OpenCV. If needed, install `numpy` and `opencv-python-headless` in a private environment. Only the scanner requires them. Paths below are relative to this skill. Use a fresh output folder for each scan.

```sh
python scripts/scan.py recording.mp4 -o review --hz 4 --adaptive
python scripts/scan.py recording.mp4 -o detail --start 0:38 --end 0:47 --hz 12 --hud
python scripts/scan.py frames -o stills --hud
python scripts/render_log.py observed.tsv -o combat.txt --json --html --title "Stage and team"
```

`--start` is inclusive, `--end` exclusive. Stills use timestamps such as `1-32.jpg`, `1-32.25.png` or `92.25.jpg`. For letterboxed or embedded 16:9 gameplay, use `--crop x,y,width,height` in original pixels. The numeric reader assumes the PC HUD and a right-side yellow counter, and can miss cropped, tinted, moving or occluded digits. Review any disagreement in the actual frame. `--adaptive` reduces sheet size and can hide short effects. Use full sampling for contested order. The renderer accepts an optional `--source` public http(s) URL. Remove private query parameters first.

## Deliver

Read [the log conventions](references/log-format.md) before writing. Produce the observed TSV and render it to a plain text log. Include the searchable HTML and the JSON step array when helpful. Check the log against the footage independently of the scanner's candidate count. Include first and last timestamps, observed coverage or gaps, the actor of the decisive action, and any unresolved ordering. For comparisons, keep predictions separate and report the earliest mismatch. Do not present a plausible clear as a matching replay.
