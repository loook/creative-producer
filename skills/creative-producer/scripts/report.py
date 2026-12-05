"""Step 4: one text dump to read before deciding families. Writes <cache>/report.txt and prints its path.

Per video: idx, duration, md5 prefix, language, top-of-frame text at 1.5 s (the wrapper/header),
VO 0-5 s (hook) || VO 5-22 s (body), or mid-frame OCR when there is little VO.
At the end: visual body groups (body_cov >= 0.6) and exact-md5 groups.
"""
import collections

from common import asr, asr_lang, load_ocr, meta, ocr_text, pairs, paths, toks, vo

D, S = paths()
m = meta(S)
A = asr(S)
LG = asr_lang(S)
P = pairs(S)
O15 = load_ocr(f"{S}/ocr15.txt")
OM = load_ocr(f"{S}/ocrmid.txt")
out = []
if not A:
    out.append("NOTE: no asr.json yet (run asr.py); hooks and bodies below are empty or OCR only.\n")
for x in m:
    i = x["i"]
    body = vo(A, i, 5, 22)
    if len(toks(vo(A, i))) < 15:
        body = "[OCR] " + ocr_text(OM, i)
    out.append(f"{i:4d} {x['dur']:5.0f}s {x['md5'][:6]} {LG.get(str(i)) or '--'} | top: {ocr_text(O15, i, 0.62)[:70]}")
    out.append(f"       hook: {vo(A, i, 0, 5)[:90]} || {body[:150]}")
N = len(m)
par = list(range(N))


def f(a):
    while par[a] != a:
        par[a] = par[par[a]]
        a = par[a]
    return a


for i in range(N):
    for j in range(i + 1, N):
        if P(i, j)[0] >= 0.6:
            par[f(i)] = f(j)
G = collections.defaultdict(list)
for i in range(N):
    G[f(i)].append(i)
M = collections.defaultdict(list)
for x in m:
    M[x["md5"]].append(x["i"])
out.append("\nVISUAL BODY GROUPS: " + str(sorted((g for g in G.values() if len(g) > 1), key=len, reverse=True)))
out.append("EXACT MD5 GROUPS: " + str([g for g in M.values() if len(g) > 1]))
open(f"{S}/report.txt", "w").write("\n".join(out) + "\n")
print(f"{S}/report.txt ({len(out)} lines, {N} videos)")
