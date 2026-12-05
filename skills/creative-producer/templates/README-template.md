# <Competitor> — N competitor videos, sorted

N files = U unique creatives + D duplicates (E exact / R re-encoded).

Structure: FORMAT / SCENARIO / file

| Folder | What it is | Unique |
|---|---|---|
| 1_<format> | one sentence: what happens in these videos | 88 |
| … | | |
| _singles | in each format: scenarios that appear in only one version in this sample | |
| _duplicates | exact copies (exact) and re-encoded copies (reencode) | D |
| _by-style | links to the unique files, by art style | |

## Key points about this competitor
2–4 paragraphs: WHAT the competitor varies between versions of one scenario (hook scene? header wrapper? art style? actor? end card? language?), with example families and counts from `_INDEX.csv`.
This describes what the competitor shows and how it varies creatives, not what performs: the folder holds no spend or results data.

## File names
Use a real file name from this folder, for example `V2-photoreal_H1c_tw-xxx_48s__17-26-13_2.mp4`:
- **V2-photoreal**: visual version (different footage of the same scenario) plus art style
- **H1**: first VO line (~5 s); H2 means a different first line
- **c**: packaging variant of the same hook (different header or title)
- **tw-xxx**: wrapper; decode EVERY code used here with the full header text
- **48s**: duration
- **17-26-13_2**: tail of the old name (the full old name is in `_INDEX.csv`)

In `_singles` names start with the scenario: `<slug>__<style>_<wrapper>_<dur>s__<tail>.mp4`

## Scenarios that appear in several formats
List of slugs and folders.

## Limits of this sort
- How formats were assigned (by eye from contact-sheet thumbnails of the opening scene).
- Whisper language (detected per video or forced), share of videos without VO.
- Wrapper state: real header codes, or all `clean` because of a watermark (then the packaging letters a, b, c carry no meaning).
- How many families have automatic slugs.

## Files
- `_INDEX.csv`: old name → new path, format, family, version, style, hook, wrapper, header text (OCR), first 5 s of VO, duration, duplicate of.
- `_undo.sh`: puts every file back and removes the folders this sort created (keeps this README).
