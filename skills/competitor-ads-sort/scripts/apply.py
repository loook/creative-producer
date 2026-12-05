"""Step 6: move the files as planned in <cache>/INDEX.csv. Run only after the user approved the plan.

Writes in the ads folder: _undo.sh (written as files move, so it is valid even if the run stops halfway),
_INDEX.csv (old name -> new path and all metadata) and _by-style/ (symlinks to unique files by art style).
"""
import csv, os, shlex, sys

from common import need, paths

D, S = paths()
R = list(csv.DictReader(open(need(S, "INDEX.csv", "plan.py"))))
for f in ("_INDEX.csv", "_undo.sh"):
    if os.path.exists(os.path.join(D, f)):
        sys.exit(f"{f} already exists in {D}: this folder was already sorted. Run _undo.sh first to redo it.")
if os.path.getmtime(f"{S}/INDEX.csv") < os.path.getmtime(f"{S}/families.json"):
    sys.exit("families.json changed after the last plan.py run: run plan.py again, check it, then apply.")
problems = [f"missing: {r['orig']}" for r in R if not os.path.exists(os.path.join(D, r["orig"]))]
problems += [f"already exists: {r['dest']}" for r in R if os.path.exists(os.path.join(D, r["dest"]))]
if problems:
    sys.exit("nothing moved:\n" + "\n".join(problems[:20]))

created = []  # folders this run creates, removed again by _undo.sh when empty
undo_path = os.path.join(D, "_undo.sh")
with open(undo_path, "w") as u:
    u.write(f"#!/bin/bash\n# Restores {D} to its state before apply.py.\ncd {shlex.quote(D)} || exit 1\n")
    os.chmod(undo_path, 0o755)
    for r in R:
        dst = os.path.join(D, r["dest"])
        d = os.path.dirname(dst)
        while d != D and not os.path.isdir(d):
            created.append(d)
            d = os.path.dirname(d)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        os.rename(os.path.join(D, r["orig"]), dst)
        u.write(f"mv -n {shlex.quote(r['dest'])} {shlex.quote(r['orig'])}\n")
        u.flush()
    n = 0
    for r in R:
        if r["duplicate_of"] or not r["style"]:
            continue
        sd = os.path.join(D, "_by-style", r["style"])
        os.makedirs(sd, exist_ok=True)
        b = os.path.basename(r["dest"])
        name = b if "/_singles/" in r["dest"] else f"{r['family']}__{b}"
        link = os.path.join(sd, name)
        if os.path.lexists(link):
            stem, ext = os.path.splitext(name)
            link = os.path.join(sd, f"{stem}__i{r['idx']}{ext}")
        os.symlink(os.path.relpath(os.path.join(D, r["dest"]), sd), link)
        n += 1
    u.write("find _by-style -type l -delete 2>/dev/null; rmdir _by-style/* _by-style 2>/dev/null\n")
    for d in sorted(set(created), key=lambda p: -p.count(os.sep)):
        u.write(f"rmdir {shlex.quote(os.path.relpath(d, D))} 2>/dev/null\n")
    u.write('rm -f _INDEX.csv; echo "restored (any _README.md is kept)"; rm -- "$0"\n')

fields = [k for k in R[0] if k != "idx"]
with open(os.path.join(D, "_INDEX.csv"), "w", newline="") as fo:
    w = csv.DictWriter(fo, fieldnames=fields, extrasaction="ignore")
    w.writeheader()
    w.writerows(R)
left = [f for f in os.listdir(D) if os.path.isfile(os.path.join(D, f)) and not f.startswith(("_", "."))]
print(f"moved {len(R)}, style links {n}, files left in the folder root: {len(left)}")
