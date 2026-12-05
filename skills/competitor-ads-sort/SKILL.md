---
name: competitor-ads-sort
description: "Analyze, not create: reverse-engineer a competitor's video ad library. Sorts a folder of downloaded competitor video ads (hundreds of Meta Ad Library mp4 files, or TikTok, Foreplay and other downloads) into formats and scripts, flags exact duplicates, re-encodes, footage versions, hook variants and art styles, and summarizes what the competitor varies and tests. Use when the user says \"sort this folder of ads\", \"organize competitor videos\", \"analyze this folder of creatives\", \"what is this competitor testing\", \"break down their creatives\", «розклади папку», «розсортуй відоси конкурента», «проаналізуй папку з креативами», or /competitor-ads-sort <path>. Not for making new ads. macOS only, local files."
---

# Sort a folder of competitor video ads

Result, inside the user's folder: `FORMAT/FAMILY/file`, a `_singles` folder in each format, `_duplicates`, `_by-style/` (symlinks), `_INDEX.csv`, `_README.md` and `_undo.sh`.

`SKILL_DIR` is the folder this file is in. Scripts are in `$SKILL_DIR/scripts/`; each takes one argument, the ads folder.
Working data goes to `~/.cache/ads-sort/runs/<folder name>-<hash>/` (the "cache"); every step prints it. Steps are resumable and the cache survives the session. Nothing in the user's folder changes until `apply.py`.

## Setup (once per machine)
```bash
PY=~/.cache/ads-sort/venv/bin/python
[ -x "$PY" ] || bash "$SKILL_DIR/setup.sh"   # checks ffmpeg, swiftc, Python 3.10+; installs deps; downloads the whisper model (~480 MB)
```
If setup fails, show the user its message (it names the install command) and stop.

## Step 1: analysis
```bash
cd "$SKILL_DIR/scripts"
$PY extract.py "<folder>"   # ffprobe, md5, frames, contact sheets, OCR (about 2 min per 200 videos)
$PY sim.py "<folder>"       # visual similarity of body and hook; run in the background
$PY asr.py "<folder>"       # whisper on the first 40 s, 3 workers (10-15 min per 200 videos); run in the background
```
Run sim and asr with `run_in_background` and wait for their completion notice; do not poll with `pgrep` (it matches itself).
Only videos in the folder root are read. Unreadable files are skipped, listed, and left in place.

While sim and asr run, **look at every contact sheet** `<cache>/sheet/s*.jpg` with Read. Each sheet holds 12 videos, 5 frames each (0.5 s, 2.5 s, 5 s, 30 % and 70 % of the duration), with the idx printed top left. Note each video's format and art style. Record only what you actually saw; if an image fails to load, read it again.
Judge the format by the opening scene (frames 1-3). Frames 4-5 are often shared end cards reused across many videos.

Then run `$PY report.py "<folder>"`. It writes `<cache>/report.txt`: per video the header text (OCR of the top of the frame at 1.5 s), language, VO 0-5 s (hook) and VO 5-22 s (body), then the visual body groups and exact-md5 groups. Read it in parts.

## Step 2: your decision, `families.json`
Write `<cache>/families.json`:
```json
{
 "formats": {
   "1_illustrated-story": {"families": {"fly-in-bottle": [45, 99, 51]}, "singles": [38, 44]},
   "2_ai-skit": {"families": {}, "singles": [91]}
 },
 "style": {"photoreal": [45, 99], "retro-collage": [51]},
 "slug": {"5": "harvard-girl-created-it"},
 "wrapper_rules": [["obliterated", "tw-obliterated"], ["reply to", "reply-comment"]],
 "wrapper_override": {"156": "clean"},
 "hook_text": {"12": "silent-intro-beach"}
}
```
- Every idx goes into exactly one format, once (plan.py checks).
- **Family = one script or story.** Decide it from the body transcript, not the picture: a competitor can run the same VO in different styles. For videos without VO use the OCR text. Auto-clustering text works badly because of the shared CTA at the end, so group by hand from the report.
  Family slugs are short English kebab-case. If the same script appears in several formats, give it the same slug in each.
- Pick formats for this competitor. Examples: ai-drama, ai-skit, ai-expert, cartoon-3d, talking-head-ugc, illustrated-story, text-post, meme-pov, ugc-real, motion-graphic, static-offer. The number prefix (`1_`) sets the folder order.
- `style`: art style of each video, from the contact sheets. Short, reusable labels: photoreal, bw-photo, surreal-oil, 3d-pixar, comic-pop, line-art, text-on-body. Real footage, text-only and meme videos can go without a style.
- `wrapper_rules`: substring of the header text (top ~38 % of the frame at 1.5 s) -> wrapper code. Take the codes from the `top:` field of the report. The first matching rule wins. With no match the wrapper is `tw-other` (an @handle is present), `title` (text at the top) or `clean`.
  Use `wrapper_override` where OCR mistook text inside the picture for a header. If the competitor uses many headers in several containers (tweet / iOS Notes / title card), you may compute codes with a small script straight into `wrapper_override` as `<container>-<header>`, for example `tw-boring`, `notes-sexy`.
  If a watermark (for example "PROTECTED") dominates the `top:` field, set every video to `clean` and say in the README that packaging letters are not meaningful.
- `hook_text` (`{"idx": "label"}`): a manual hook label for videos with a silent intro (music, no speech). Whisper invents phrases on silence, so each file gets its own H and duplicates stop matching. The same label gives the same H, and the duplicate check compares the label.
- `slug`: for singles whose automatic slug (first 5 words of the hook) came out badly (no VO, song lyrics).
- Names used in file names (formats, families, styles, slugs, wrapper codes) must be plain kebab-case: letters, digits, `-`, `.`, `_`.

## Step 3: plan, approval, move
```bash
$PY plan.py "<folder>"    # moves nothing: prints folder counts, writes <cache>/plan.txt and <cache>/INDEX.csv
```
Read `plan.txt`. Families with a single unique video go to `_singles` automatically. Duplicates are files with the same footage, wrapper and duration (+-1 s); they are only searched within a family.
If something is wrong, fix `families.json` and run plan.py again.

**Show the user a summary (formats with counts, the largest families, the number of duplicates) and wait for an explicit yes before moving anything.** Then:
```bash
$PY apply.py "<folder>"   # moves files, writes _INDEX.csv, _undo.sh and _by-style/
```
Check afterwards: the moved count equals the plan, and no videos are left in the root except skipped unreadable files.

## Step 4: `_README.md` in the result folder
Write `<folder>/_README.md` from `$SKILL_DIR/templates/README-template.md`. Every number in it must come from `_INDEX.csv` or a script output; mark what you saw on contact sheets and what is your inference, and write "not counted" rather than estimate.

## File names
`V2-photoreal_H1c_tw-notinschool_48s__17-26-13_2.mp4`
- **V2-photoreal**: visual version (different footage of the same script) plus art style
- **H1**: first VO line (~5 s); H2 is a different first line
- **c**: packaging variant of the same hook (different header or title)
- **tw-notinschool**: wrapper code
- **48s**: duration
- **17-26-13_2**: tail of the old file name (the full old name is in `_INDEX.csv`)

Singles: `<slug>__<style>_<wrapper>_<dur>s__<tail>.mp4`. Duplicates: `_duplicates/<name>__exact-dupN` or `__reencode-dupN`.

## Pitfalls
- Short videos (< 30 s) are compared by their first 6 s and the OCR of the middle frame; there is too little body for frame matching.
- Long AI dramas with a silent music intro: whisper hallucinates on silence, so hooks and duplicates fall apart. Set `hook_text` by hand.
- Language is detected per video. To force one: `LANG_FORCE=en $PY asr.py "<folder>"`.
- Contact-sheet idx: always use the number printed on the image.
- Do not run `extract.py` on a sorted folder (it refuses). The cache keeps the idx numbering; to redo a sort, run `_undo.sh` first, then plan and apply again.
- `_undo.sh` moves every file back, removes the folders and `_by-style` it created and `_INDEX.csv`, and keeps `_README.md`.
- A cache is tied to the folder's absolute path: moving or renaming the folder starts a new cache.
- `sim.py` grows with the square of the number of videos; at 1,000+ videos expect it to take a while.
