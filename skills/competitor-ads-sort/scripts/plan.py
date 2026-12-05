"""Step 5: families.json (written by Claude) -> INDEX.csv preview + folder counts. Moves nothing.

Within a family: V# = distinct footage (visual version), H# = distinct opening line (VO 0-4.5 s, or top OCR if no VO),
letter = packaging variant (wrapper + header text). Duplicates (same footage, wrapper and duration +-1 s) go to _duplicates.
Writes <cache>/INDEX.csv and <cache>/plan.txt; prints the folder counts.
"""
import collections, csv, json, os, re, sys

from common import asr, jac, load_ocr, meta, need, ocr_text, pairs, paths, toks, vo

D, S = paths()
m = meta(S)
A = asr(S)
P = pairs(S)
O15 = load_ocr(f"{S}/ocr15.txt")
OM = load_ocr(f"{S}/ocrmid.txt")
try:
    cfg = json.load(open(need(S, "families.json", "the families.json decision (see SKILL.md)")))
except json.JSONDecodeError as e:
    sys.exit(f"families.json is not valid JSON: {e}")
if not isinstance(cfg.get("formats"), dict) or not cfg["formats"]:
    sys.exit('families.json needs a non-empty "formats" object')

N = len(m)
listed = [i for spec in cfg["formats"].values() for ids in list(spec.get("families", {}).values()) + [spec.get("singles", [])] for i in ids]
bad = [i for i in listed if not isinstance(i, int) or not 0 <= i < N]
if bad:
    sys.exit(f"families.json lists idx values that do not exist (valid: 0..{N - 1}): {bad[:20]}")
SAFE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
names = (list(cfg["formats"]) + [f for spec in cfg["formats"].values() for f in spec.get("families", {})]
         + list(cfg.get("style", {})) + list(cfg.get("slug", {}).values()) + [v for _, v in cfg.get("wrapper_rules", [])]
         + list(cfg.get("wrapper_override", {}).values()))
unsafe = [n for n in names if not isinstance(n, str) or not SAFE.match(n)]
if unsafe:
    sys.exit(f"format, family, style, slug and wrapper names go into file names, so use plain kebab-case "
             f"(letters, digits, - . _): {unsafe[:10]}")

STYLE = {i: s for s, ids in cfg.get("style", {}).items() for i in ids}
SLUG = {int(k): v for k, v in cfg.get("slug", {}).items()}
RULES = cfg.get("wrapper_rules", [])
OVR = cfg.get("wrapper_override", {})
HOOK = {int(k): v for k, v in cfg.get("hook_text", {}).items()}  # manual hook label where whisper hallucinates on a silent intro


def wrapper(i):
    top = ocr_text(O15, i, 0.62).lower()
    if str(i) in OVR:
        return OVR[str(i)], top
    for k, v in RULES:
        if k.lower() in top:
            return v, top
    if "@" in top:
        return "tw-other", top
    if any(len(t.split()) >= 2 for y0, y1, t in O15.get(i, []) if y1 > 0.62):
        return "title", top
    return "clean", top


W, WT = {}, {}
for x in m:
    W[x["i"]], WT[x["i"]] = wrapper(x["i"])


def ts(fn):
    """Tail of the old file name kept in the new one: '17-26-13_2' for Meta Ad Library downloads, else the last 20 chars."""
    r = re.search(r"(\d\d-\d\d-\d\d_\d+)( - \d+)?\.\w+$", fn)
    return r.group(0).rsplit(".", 1)[0].replace(" - ", "-") if r else re.sub(r"\W+", "-", fn.rsplit(".", 1)[0])[-20:].strip("-")


def slug(s, n=5):
    return "-".join([w.replace("'", "") for w in toks(s) if w.isascii() and w.replace("_", "") and w != "music"][:n]) or "untitled"


def hook_text(i):
    return HOOK[i] if i in HOOK else vo(A, i, 0, 4.5) if len(toks(vo(A, i))) > 15 else ocr_text(O15, i)


def hook5(i):
    return HOOK.get(i) or vo(A, i, 0, 5)


def short(i):
    return m[i]["dur"] < 30


def same_visual(i, j):
    c, o, h = P(i, j)
    return (h >= 0.9 and jac(ocr_text(OM, i), ocr_text(OM, j)) >= 0.6) if short(i) else c >= 0.6


def is_dup(i, j):
    c, o, h = P(i, j)
    if abs(m[i]["dur"] - m[j]["dur"]) > 1 or W[i] != W[j]:
        return False
    if m[i]["md5"] == m[j]["md5"]:
        return True
    if short(i):
        return h >= 0.9 and jac(ocr_text(OM, i), ocr_text(OM, j)) >= 0.8 and jac(ocr_text(O15, i), ocr_text(O15, j)) >= 0.6
    return c >= 0.95 and h >= 0.9 and jac(hook5(i), hook5(j)) >= 0.6 and (WT[i] == WT[j] or jac(WT[i], WT[j]) >= 0.5)


rows = []


def place(fmt, fam, ids, single):
    folder = f"{fmt}/_singles" if single else f"{fmt}/{fam}"
    V = []
    for i in sorted(ids, key=lambda i: -m[i]["dur"]):
        for g in V:
            if same_visual(i, g[0]):
                g.append(i)
                break
        else:
            V.append([i])
    V.sort(key=lambda g: -len(g))
    H = []
    for i in ids:
        for g in H:
            if jac(hook_text(i), g[1]) >= 0.5:
                g[0].append(i)
                break
        else:
            H.append(([i], hook_text(i)))
    hid = {i: k + 1 for k, (g, _) in enumerate(H) for i in g}
    letters = collections.defaultdict(dict)
    for vn, g in enumerate(V, 1):
        reps = []
        for i in g:
            for r in reps:
                if is_dup(i, r[0]):
                    r.append(i)
                    break
            else:
                reps.append([i])
        for r in reps:
            x = r[0]
            L = letters[hid[x]]
            key = (W[x], WT[x][:40])
            if key not in L:
                L[key] = chr(97 + len(L)) if len(L) < 26 else f"z{len(L)}"
            sty = STYLE.get(x, "")
            tail = f"{W[x]}_{round(m[x]['dur'])}s__{ts(m[x]['file'])}{os.path.splitext(m[x]['file'])[1].lower()}"
            name = f"{fam}__{sty + '_' if sty else ''}{tail}" if single else f"V{vn}{'-' + sty if sty else ''}_H{hid[x]}{L[key]}_{tail}"
            stem, ext = os.path.splitext(name)
            for k, d in enumerate(r):
                kind = "exact" if m[d]["md5"] == m[x]["md5"] else "reencode"
                dest = f"{folder}/{name}" if k == 0 else f"_duplicates/{stem}__{kind}-dup{k}{os.path.splitext(m[d]['file'])[1].lower()}"
                rows.append(dict(orig=m[d]["file"], dest=dest, format=fmt, family=fam, version=f"V{vn}", style=sty,
                                 hook_script=f"H{hid[x]}", hook_variant=f"H{hid[x]}{L[key]}", wrapper=W[x],
                                 header_text=re.sub(r"\s+", " ", WT[x])[:120], vo_hook=vo(A, x, 0, 5)[:150],
                                 dur=round(m[d]["dur"], 1), duplicate_of=(m[x]["file"] if k else ""), idx=d))


def nuniq(ids):
    reps = []
    for i in ids:
        if not any(is_dup(i, r) for r in reps):
            reps.append(i)
    return len(reps)


for fmt, spec in cfg["formats"].items():
    for fam, ids in spec.get("families", {}).items():
        if ids:
            place(fmt, fam, ids, nuniq(ids) == 1)
    for i in spec.get("singles", []):
        place(fmt, SLUG.get(i) or slug(hook_text(i)), [i], True)

got = collections.Counter(r["idx"] for r in rows)
missing = [x["i"] for x in m if x["i"] not in got]
twice = sorted(k for k, v in got.items() if v > 1)
if missing or twice:
    sys.exit(f"every idx must appear exactly once in families.json.\nmissing ({len(missing)}): {missing}\nlisted twice ({len(twice)}): {twice}")
seen = collections.Counter(r["dest"] for r in rows)
for r in rows:  # rare: two different files end up with the same new name
    if seen[r["dest"]] > 1:
        stem, ext = os.path.splitext(r["dest"])
        r["dest"] = f"{stem}__i{r['idx']}{ext}"
assert len({r["dest"] for r in rows}) == len(rows), "name collision"

with open(f"{S}/INDEX.csv", "w", newline="") as fo:
    w = csv.DictWriter(fo, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
lines = [f"{r['idx']:4d} {r['dest']}" for r in sorted(rows, key=lambda r: r["dest"])]
c = collections.Counter(os.path.dirname(r["dest"]) for r in rows)
lines += [""] + [f"{c[k]:5d}  {k}" for k in sorted(c)]
dups = sum(1 for r in rows if r["duplicate_of"])
lines.append(f"\n{len(rows)} files = {len(rows) - dups} unique + {dups} duplicates")
open(f"{S}/plan.txt", "w").write("\n".join(lines) + "\n")
print("\n".join(lines[len(rows) + 1:]))
print(f"full plan (one line per file): {S}/plan.txt")
