"""Shared paths and loaders. Every pipeline script is called as: <script>.py <ads-folder>

Working data lives in $ADS_SORT_HOME (default ~/.cache/ads-sort):
  runs/<folder name>-<hash of absolute path>/   one cache per ads folder
  bin/ocr                                       compiled macOS Vision OCR helper
"""
import hashlib, json, os, re, sys

VIDEO_EXT = (".mp4", ".mov", ".m4v", ".webm")
HOME = os.path.expanduser(os.environ.get("ADS_SORT_HOME", "~/.cache/ads-sort"))
HERE = os.path.dirname(os.path.abspath(__file__))


def folder():
    if len(sys.argv) < 2:
        sys.exit(f"usage: {os.path.basename(sys.argv[0])} <ads-folder>")
    D = os.path.abspath(os.path.expanduser(sys.argv[1]))
    if not os.path.isdir(D):
        sys.exit(f"not a folder: {D}")
    return D


def cache_dir(D):
    """One cache per absolute folder path, so two folders with the same name never share a cache."""
    return os.path.join(HOME, "runs", f"{os.path.basename(D)}-{hashlib.sha1(D.encode()).hexdigest()[:8]}")


def paths():
    D = folder()
    S = cache_dir(D)
    for d in ("fr", "strip", "sheet", "f15", "fmid"):
        os.makedirs(f"{S}/{d}", exist_ok=True)
    return D, S


def need(S, name, step):
    p = os.path.join(S, name)
    if not os.path.exists(p):
        sys.exit(f"{name} not found in {S}: run {step} first")
    return p


def meta(S):
    return json.load(open(need(S, "meta.json", "extract.py")))


def load_ocr(fn):
    """{idx: [(y0, y1, text)]}. y is Vision's normalized bottom-up coordinate (1 = top of frame).
    Input format (ocr.swift): a '##<image path>' line per image, then 'minY|maxY|width|text' lines."""
    o, cur = {}, None
    if not os.path.exists(fn):
        return o
    for line in open(fn, encoding="utf-8", errors="replace"):
        line = line.rstrip("\n")
        if line.startswith("##") and line.endswith(".png"):
            cur = int(os.path.splitext(os.path.basename(line[2:]))[0])
            o[cur] = []
        elif cur is not None and line.count("|") >= 3:
            y0, y1, _, t = line.split("|", 3)
            try:
                o[cur].append((float(y0), float(y1), t))
            except ValueError:
                pass
    return o


def ocr_text(o, i, ymin=0.0):
    return " ".join(t for y0, y1, t in sorted(o.get(i, []), key=lambda r: -r[1]) if y1 > ymin)


def asr(S):
    p = f"{S}/asr.json"
    return json.load(open(p)) if os.path.exists(p) else {}


def asr_lang(S):
    p = f"{S}/asr_lang.json"
    return json.load(open(p)) if os.path.exists(p) else {}


def vo(A, i, t0=0, t1=999):
    """Voice-over text of video i between t0 and t1 seconds."""
    return "".join(w[2] for w in A.get(str(i), []) if t0 <= w[0] < t1).strip()


def toks(s):
    """Lower-case word tokens in any script (Latin, Cyrillic, Arabic...)."""
    return re.findall(r"[\w']+", s.lower())


def jac(a, b):
    """Jaccard similarity of two texts' word sets. Two empty texts count as identical (both silent / no text)."""
    a, b = set(toks(a)), set(toks(b))
    if not a and not b:
        return 1.0
    return len(a & b) / len(a | b)


def pairs(S):
    P = json.load(open(need(S, "pairs.json", "sim.py")))
    return lambda a, b: P[f"{min(a, b)},{max(a, b)}"]  # -> (body_cov, offset, hook_sim)
