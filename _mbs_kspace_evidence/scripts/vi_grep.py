# -*- coding: utf-8 -*-
"""Search the readable text of all VIs (plain + inflated zlib blocks) for a regex.
    python vi_grep.py "DeflMax|L3Mod" [folder]"""
import os
import re
import sys

from vi_strings import blobs, strings


def vi_text(path):
    data = open(path, "rb").read()
    parts = strings(data, 3)
    for _, out in blobs(data):
        parts += strings(out, 3)
    return parts


def main():
    pat = re.compile(sys.argv[1], re.I)
    root = sys.argv[2] if len(sys.argv) > 2 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for dp, dn, fn in os.walk(root):
        dn[:] = [d for d in dn if not d.startswith("_")]
        for f in fn:
            if f.lower().endswith((".vi", ".ctl")):
                hits = sorted({s for s in vi_text(os.path.join(dp, f)) if pat.search(s)})
                if hits:
                    print("%s: %s" % (os.path.relpath(os.path.join(dp, f), root), " | ".join(hits)[:400]))


if __name__ == "__main__":
    main()
