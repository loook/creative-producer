"""Step 1: probe every video in the folder root and cache what the later steps need.

Per video: md5, duration, size, 4 fps 32x32 gray frames (fr/NNNN.npy), a 5-frame strip (0.5 s, 2.5 s, 5 s, 30 %, 70 %),
and two frames for OCR (1.5 s for the header/wrapper, the middle for text walls).
Writes <cache>/meta.json, sheet/sNNN.jpg (12 videos per contact sheet, idx printed on each), ocr15.txt, ocrmid.txt.
Unreadable files are skipped and listed; they stay where they are.
"""
import hashlib, json, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from common import HERE, HOME, VIDEO_EXT, paths

D, S = paths()
if os.path.exists(f"{D}/_INDEX.csv") or os.path.exists(f"{D}/_undo.sh"):
    sys.exit(f"{D} is already sorted (_INDEX.csv or _undo.sh exists). The cache stays valid: {S}\n"
             "To start over, run _undo.sh in that folder first.")
files = sorted(f for f in os.listdir(D) if f.lower().endswith(VIDEO_EXT) and not f.startswith("."))
if not files:
    sys.exit(f"no videos in the root of {D} (looked for {', '.join(VIDEO_EXT)})")
TW, TH = 108, 192  # strip cell size (9:16); other aspect ratios are letterboxed


def run(cmd):
    return subprocess.run(cmd, capture_output=True)


def probe(f):
    r = run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", os.path.join(D, f)])
    try:
        pr = json.loads(r.stdout or b"{}")
        v = [s for s in pr.get("streams", []) if s.get("codec_type") == "video"]
        dur = float(pr["format"]["duration"])
    except (ValueError, KeyError, TypeError):
        return None
    if not v or dur <= 0:
        return None
    return dict(file=f, dur=dur, w=v[0].get("width"), h=v[0].get("height"),
                audio=any(s.get("codec_type") == "audio" for s in pr["streams"]), size=os.path.getsize(os.path.join(D, f)))


with ThreadPoolExecutor(8) as ex:
    probed = list(ex.map(probe, files))
bad = [f for f, x in zip(files, probed) if x is None]
if bad:
    print(f"skipped {len(bad)} unreadable file(s), left in place: " + ", ".join(bad[:10]) + (" ..." if len(bad) > 10 else ""), file=sys.stderr)
m = [dict(i=i, **x) for i, x in enumerate(x for x in probed if x)]
if not m:
    sys.exit("no readable videos")

old = f"{S}/meta.json"
if os.path.exists(old) and [x["file"] for x in json.load(open(old))] != [x["file"] for x in m]:
    sys.exit(f"the cache {S} was built from a different set of files, so its idx numbers no longer match.\n"
             f"Delete that cache folder to start over.")


def md5(p):
    h = hashlib.md5()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def one(x):
    i, p, dur = x["i"], os.path.join(D, x["file"]), x["dur"]
    raw = run(["ffmpeg", "-v", "error", "-i", p, "-vf", "fps=4,scale=32:32,format=gray", "-f", "rawvideo", "-"]).stdout
    np.save(f"{S}/fr/{i:04d}.npy", np.frombuffer(raw[: len(raw) // 1024 * 1024], np.uint8).reshape(-1, 32, 32))
    ins = []
    for t in (0.5, 2.5, 5, dur * 0.3, dur * 0.7):
        ins += ["-ss", f"{max(0.0, min(t, dur - 0.2)):.2f}", "-i", p]
    cell = f"scale={TW}:{TH}:force_original_aspect_ratio=decrease,pad={TW}:{TH}:(ow-iw)/2:(oh-ih)/2,setsar=1"
    fc = "".join(f"[{k}:v]{cell}[v{k}];" for k in range(5)) + "".join(f"[v{k}]" for k in range(5)) + "hstack=5"
    strip = f"{S}/strip/{i:04d}.jpg"
    if run(["ffmpeg", "-v", "error", "-y", *ins, "-filter_complex", fc, "-frames:v", "1", "-q:v", "4", strip]).returncode:
        Image.new("RGB", (TW * 5, TH), "gray").save(strip)
    for t, d in ((min(1.5, dur / 2), "f15"), (max(0.0, min(dur * 0.5, dur - 2)), "fmid")):
        run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", p, "-frames:v", "1", "-vf", "scale=720:-1", f"{S}/{d}/{i:04d}.png"])
    x["md5"] = md5(p)
    return x


with ThreadPoolExecutor(8) as ex:
    for n, _ in enumerate(ex.map(one, m), 1):
        if n % 50 == 0 or n == len(m):
            print(f"frames {n}/{len(m)}", file=sys.stderr)
json.dump(m, open(f"{S}/meta.json", "w"), indent=1)

# Contact sheets: 12 strips per image (2 columns x 6), idx printed in the top-left corner of each strip.
try:
    font = ImageFont.load_default(size=22)
except TypeError:
    font = ImageFont.load_default()
for k in range(0, len(m), 12):
    out = Image.new("RGB", (TW * 5 * 2 + 10, TH * 6), "white")
    for n, x in enumerate(m[k:k + 12]):
        im = Image.open(f"{S}/strip/{x['i']:04d}.jpg").convert("RGB")
        d = ImageDraw.Draw(im)
        d.rectangle((0, 0, 62, 28), fill="black")
        d.text((4, 2), str(x["i"]), fill="yellow", font=font)
        out.paste(im, ((n // 6) * (TW * 5 + 10), (n % 6) * TH))
    out.save(f"{S}/sheet/s{k // 12:03d}.jpg", quality=80)

# OCR with macOS Vision; the helper is compiled once into $ADS_SORT_HOME/bin.
ocr = f"{HOME}/bin/ocr"
src = f"{HERE}/ocr.swift"
if not os.path.exists(ocr) or os.path.getmtime(ocr) < os.path.getmtime(src):
    os.makedirs(os.path.dirname(ocr), exist_ok=True)
    subprocess.run(["swiftc", "-O", src, "-o", ocr], check=True)
for d, name in (("f15", "ocr15.txt"), ("fmid", "ocrmid.txt")):
    imgs = [f"{S}/{d}/{x['i']:04d}.png" for x in m if os.path.exists(f"{S}/{d}/{x['i']:04d}.png")]
    with open(f"{S}/{name}", "w") as fo:
        for k in range(0, len(imgs), 300):
            subprocess.run([ocr, *imgs[k:k + 300]], stdout=fo, check=True)

sheets = (len(m) + 11) // 12
print(f"{len(m)} videos, {len(set(x['md5'] for x in m))} unique md5, {sheets} contact sheets, "
      f"{sum(not x['audio'] for x in m)} without audio -> {S}")
