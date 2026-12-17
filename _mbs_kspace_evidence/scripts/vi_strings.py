# -*- coding: utf-8 -*-
"""
Readable text inside a LabVIEW VI without LabVIEW: every zlib-compressed block (block diagram heap BDHb,
front panel heap FPHb, ...) is inflated and its printable strings are listed, together with the plain
resource blocks (sub-VI names, labels).  Labels / comments / sub-VI names only - not the wiring.

    python vi_strings.py ..\\CoerceDeflXY.vi [--min 3]
"""
import re
import sys
import zlib


def blobs(data):
    for m in re.finditer(rb"\x78[\x01\x5e\x9c\xda]", data):
        i = m.start()
        try:
            d = zlib.decompressobj()
            out = d.decompress(data[i:i + 4_000_000])
            if len(out) > 16 and d.eof:
                yield i, out
        except zlib.error:
            continue


def strings(buf, n=3):
    return [s.decode("latin-1") for s in re.findall(rb"[\x20-\x7e\xb0\xb5]{%d,}" % n, buf)]


def main():
    path = sys.argv[1]
    n = int(sys.argv[sys.argv.index("--min") + 1]) if "--min" in sys.argv else 3
    data = open(path, "rb").read()
    print("== plain blocks")
    print(" | ".join(s for s in strings(data, max(n, 4))[:400]))
    for off, out in blobs(data):
        s = strings(out, n)
        if s:
            print("== zlib @%d (%d bytes)" % (off, len(out)))
            print(" | ".join(s))


if __name__ == "__main__":
    main()
