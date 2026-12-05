# Competitor ads sort

A Claude skill that takes a folder of downloaded competitor video ads (for example a few hundred Meta Ad Library mp4 files named `Ad Library - - <date> <time>_N.mp4`) and sorts it into `FORMAT / SCENARIO / file`. Along the way it finds exact duplicates and re-encodes, different footage of the same script, different opening lines (hooks), different packaging of the same hook, and art styles, and it names every file so those differences are readable at a glance.

Use it to see what a competitor tests and how it varies one idea across many creatives. It works only on files you already have; it downloads nothing.

## What you get

In the folder you point it at:
- `FORMAT/FAMILY/V2-photoreal_H1c_tw-notinschool_48s__17-26-13_2.mp4`: format, scenario, footage version, art style, hook, packaging variant, wrapper, duration and the tail of the old name.
- `FORMAT/_singles/`: scenarios that appear only once in the sample.
- `_duplicates/`: exact copies and re-encoded copies, each named after its original.
- `_by-style/`: symlinks to unique files grouped by art style.
- `_INDEX.csv`: old name, new path and all metadata (header text, first 5 s of voice-over, duration, duplicate of).
- `_README.md`: what the competitor varies between versions of a scenario, with counts.
- `_undo.sh`: puts everything back.

## How it works

Scripts do the measuring; Claude makes the judgment calls.

1. `extract.py`: ffprobe, md5, low-res frames, contact sheets (12 videos per image) and macOS Vision OCR of two frames per video.
2. `sim.py`: frame-hash similarity between every pair of videos, for the body and for the first 6 s.
3. `asr.py`: faster-whisper transcript of the first 40 s, language detected per video, offline after the first model download.
4. `report.py`: one text dump per video (header text, hook, body).
5. Claude reads every contact sheet and the report, then writes `families.json`: formats, scenario families, art styles and wrapper rules.
6. `plan.py`: works out versions, hooks, packaging variants and duplicates, and prints the plan. Nothing moves yet.
7. After you approve the plan, `apply.py` moves the files and writes `_INDEX.csv`, `_undo.sh` and `_by-style/`.

## Requirements

- macOS (OCR uses Apple Vision through a small Swift helper).
- ffmpeg (`brew install ffmpeg`), Xcode command line tools for `swiftc` (`xcode-select --install`), Python 3.10+.
- About 700 MB of disk: ~240 MB for the Python environment and ~465 MB for the whisper `small` model (in `~/.cache/huggingface`).
- A Claude client with a shell and file reading: tested with Claude Code in the Claude desktop app.

`setup.sh` checks all of this, creates a virtualenv in `~/.cache/ads-sort/venv`, compiles the OCR helper and downloads the model. Claude runs it on first use; you can also run it yourself:

```bash
bash skills/competitor-ads-sort/setup.sh
```

## Install

**Claude Code:** load the repo as a plugin, or copy the skill folder into your skills directory.

```bash
claude --plugin-dir /path/to/competitor-ads-sort
```

```bash
cp -R skills/competitor-ads-sort ~/.claude/skills/
```

## Usage

Ask Claude in plain words, for example:
- "Sort the competitor videos in ~/Downloads/BrandX."
- "Analyze this folder of creatives and find the duplicates."
- `/competitor-ads-sort ~/Downloads/BrandX`

Claude runs the analysis, reads all contact sheets, proposes formats and families, shows you the plan and asks before moving any file.

## Files

| File | Purpose |
|---|---|
| `skills/competitor-ads-sort/SKILL.md` | The skill: steps, the `families.json` format, naming, pitfalls |
| `scripts/*.py`, `scripts/ocr.swift` | The pipeline steps above |
| `setup.sh`, `requirements.txt` | One-time environment setup |
| `templates/README-template.md` | Structure of the `_README.md` written into the sorted folder |
| `tests/smoke_test.sh` | End-to-end test on synthetic videos (speech from macOS `say`) |

## Cost and scale

From earlier runs on Apple Silicon: `extract.py` takes about 2 minutes per 200 videos and `asr.py` 10 to 15 minutes per 200 videos. `sim.py` grows with the square of the number of videos. The skill has been used on folders of up to about 1,150 videos. Claude reads one contact sheet per 12 videos, so token use grows with the folder size.

## Known limits

- Formats and families are Claude's judgment from thumbnails and transcripts, not ground truth. The README it writes says what was counted and what was seen.
- Duplicates are only searched within a family.
- Whisper invents words over silent or music-only intros; those videos need a manual hook label (see `SKILL.md`).
- OCR of the header area is thrown off by watermarks; packaging letters are then meaningless and the README says so.
- Only videos in the folder root are read; subfolders are ignored.
- No data on spend or performance: the result shows what a competitor runs, not what works.

## Test

```bash
bash tests/smoke_test.sh
```

It builds a folder with an exact copy, a re-encode, a hook variant, a second scenario, a silent square video and a corrupt file, runs every step, checks the plan and the moved layout, and checks that `_undo.sh` restores the folder exactly.

## License

MIT. See [LICENSE](LICENSE).
