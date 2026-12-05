"""Step 2: pairwise visual similarity from the cached 32x32 frames (2 fps, 64-bit dHash per frame).

pairs.json["i,j"] = (body_cov, offset, hook_sim)
  body_cov: share of frames after the first 6 s that match (Hamming distance <= 10 bits) at the best offset within +-10 s
  offset:   that best offset, in half-seconds
  hook_sim: share of the first 6 s of frames that match frame to frame
Cost grows with the square of the number of videos.
"""
import json, sys

import numpy as np

from common import meta, paths

D, S = paths()
m = meta(S)
N = len(m)
THR, HOOK = 10, 12  # bits; frames (6 s at 2 fps)


def dh(fr):
    if len(fr) == 0:
        return np.zeros(0, np.uint64)
    y = fr.astype(np.float32).reshape(-1, 8, 4, 32).mean(2)
    cols = np.stack([y[:, :, int(round(c * 31 / 8))] for c in range(9)], 2)
    return np.packbits((cols[:, :, 1:] > cols[:, :, :-1]).reshape(-1, 64), axis=1).view(">u8").ravel().astype(np.uint64)


H = [dh(np.load(f"{S}/fr/{i:04d}.npy")[::2]) for i in range(N)]
res = {}
for i in range(N):
    a = H[i]
    A = a[HOOK:]
    for j in range(i + 1, N):
        b = H[j]
        best = (0.0, 0)
        for o in range(-20, 21):
            s = HOOK + o
            if s < 0:
                continue
            B = b[s:s + len(A)]
            L = len(B)
            if L < 20:
                continue
            cov = (np.bitwise_count(A[:L] ^ B) <= THR).sum() / max(1, min(len(A), len(b) - HOOK))
            if cov > best[0]:
                best = (float(cov), o)
        hl = min(HOOK, len(a), len(b))
        hook = float((np.bitwise_count(a[:hl] ^ b[:hl]) <= THR).mean()) if hl else 0.0
        res[f"{i},{j}"] = (round(best[0], 3), best[1], round(hook, 3))
    if (i + 1) % 100 == 0:
        print(f"sim {i + 1}/{N}", file=sys.stderr)
json.dump(res, open(f"{S}/pairs.json", "w"))
print("pairs:", len(res))
