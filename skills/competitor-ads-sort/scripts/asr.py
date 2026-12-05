"""Step 3: word-level transcript of the first 40 s of every video with faster-whisper on CPU.

Language is detected per video and saved to asr_lang.json; set LANG_FORCE=en (or another code) to force one.
Resumable: rerun to continue after an interruption. The model downloads once (internet needed the first time),
then runs offline.
Env: ASR_MODEL (default small), ASR_WORKERS (default 3), ASR_THREADS per worker (default 4), ASR_SECONDS (default 40).
"""
import collections, json, os, subprocess, sys

from common import meta, paths

D, S = paths()
m = meta(S)
WORKERS = int(os.environ.get("ASR_WORKERS", "3"))

if len(sys.argv) == 2:  # parent: fetch the model once, then fan out to workers
    from faster_whisper.utils import download_model
    model_dir = download_model(os.environ.get("ASR_MODEL", "small"))
    env = dict(os.environ, HF_HUB_OFFLINE="1", ASR_MODEL_DIR=model_dir)
    ps = [subprocess.Popen([sys.executable, __file__, sys.argv[1], str(w)], env=env) for w in range(WORKERS)]
    failed = [w for w, p in enumerate(ps) if p.wait() != 0]
    out, lang = {}, {}
    for w in range(WORKERS):
        for name, d in ((f"asr_w{w}.json", out), (f"asr_lang_w{w}.json", lang)):
            if os.path.exists(f"{S}/{name}"):
                d.update(json.load(open(f"{S}/{name}")))
    json.dump(out, open(f"{S}/asr.json", "w"))
    json.dump(lang, open(f"{S}/asr_lang.json", "w"))
    voiced = sum(1 for v in out.values() if len(v) >= 15)
    print(f"transcribed {len(out)}/{len(m)}, {voiced} with 15+ words | languages: "
          f"{dict(collections.Counter(v for v in lang.values() if v).most_common(8))}")
    if failed or len(out) < len(m):
        sys.exit(f"incomplete: worker(s) {failed} failed; rerun asr.py to resume")
    sys.exit()

import numpy as np
from faster_whisper import WhisperModel

W = int(sys.argv[2])
fo, fl = f"{S}/asr_w{W}.json", f"{S}/asr_lang_w{W}.json"
out = json.load(open(fo)) if os.path.exists(fo) else {}
lang = json.load(open(fl)) if os.path.exists(fl) else {}
FORCE = os.environ.get("LANG_FORCE") or None
SEC = os.environ.get("ASR_SECONDS", "40")
model = WhisperModel(os.environ["ASR_MODEL_DIR"], device="cpu", compute_type="int8",
                     cpu_threads=int(os.environ.get("ASR_THREADS", "4")))
for x in m:
    k = str(x["i"])
    if k in out or x["i"] % WORKERS != W:
        continue
    words, lg = [], None
    if x.get("audio", True):
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", os.path.join(D, x["file"]), "-t", SEC, "-vn",
                              "-ac", "1", "-ar", "16000", "-f", "f32le", "-"], capture_output=True).stdout
        audio = np.frombuffer(raw[: len(raw) // 4 * 4], np.float32)
        if audio.size >= 16000 // 2:
            try:
                segs, info = model.transcribe(audio, language=FORCE, word_timestamps=True, beam_size=1)
                words = [(w.start, w.end, w.word) for s in segs for w in (s.words or [])]
                lg = info.language
            except Exception as e:  # one bad file must not stop the run
                print(f"asr failed for idx {k} ({x['file']}): {e}", file=sys.stderr)
    out[k], lang[k] = words, lg
    json.dump(out, open(fo, "w"))
    json.dump(lang, open(fl, "w"))
