"""Extract the few signals the report figures need from the large LTspice .raw files (sim/), as small min/max-binned
arrays in sim/figcache/*.npz.  Usage: python figdata.py <case-prefix|harmonics> [...]   (reads only the needed columns)"""
import json
import pathlib
import sys

import numpy as np

SIM = pathlib.Path(__file__).resolve().parent.parent / "sim"
CACHE = SIM / "figcache"
COLS = ["v(vo)", "i(l2)", "i(rline)", "v(ls)", "v(nn)", "v(w)", "v(go)", "v(ss)", "v(latch)", "v(vea)", "v(gate)"]


def open_raw(path):
    with open(path, "rb") as f:
        head = f.read(200000)
    key = "Binary:\n".encode("utf-16-le")
    i = head.find(key)
    lines = head[:i].decode("utf-16-le").splitlines()
    k = next(n for n, s in enumerate(lines) if s.startswith("Variables:"))
    names = [s.split()[1].lower() for s in lines[k + 1:] if len(s.split()) >= 3]
    n = int(next(s for s in lines if s.startswith("No. Points")).split(":")[1])
    v = "<f8" if "double" in next(s for s in lines if s.startswith("Flags")) else "<f4"      # .options numdgt=7 -> double
    dt = np.dtype([(names[0], "<f8")] + [(c, v) for c in names[1:]])
    return np.memmap(path, dtype=dt, mode="r", offset=i + len(key), shape=(n,)), names


def binned(t, y, edges):
    """min and max of y in every bin (bins are contiguous index ranges)"""
    idx = np.unique(np.clip(np.searchsorted(t, edges[:-1]), 0, len(t) - 1))
    return t[idx], np.minimum.reduceat(y, idx), np.maximum.reduceat(y, idx)


def main(prefix):
    path = next(p for p in sorted(SIM.glob(prefix + "*.raw")) if not p.name.endswith(".op.raw"))
    m, names = open_raw(path)
    t = np.abs(np.asarray(m[names[0]]))
    steady = prefix[0] == "g"
    t0 = t[-1] - 0.04 if steady else 0.0
    i0 = np.searchsorted(t, t0)
    t = t[i0:]
    edges = np.linspace(t[0], t[-1], 2001 if steady else 6001)
    out = {}
    for c in COLS:
        if c in names:
            y = np.asarray(m[c][i0:], dtype=float)
            tb, lo, hi = binned(t, y, edges)
            out["t"], out[c + "|lo"], out[c + "|hi"] = tb, lo, hi
            if steady and c in ("i(l2)", "v(gate)", "v(w)"):          # zoom at the crest of the last half cycle, 5 periods
                w = (t > t[-1] - 0.015) & (t < t[-1] - 0.0149)
                out["tz"], out[c + "|z"] = t[w], y[w]
    CACHE.mkdir(exist_ok=True)
    np.savez_compressed(CACHE / f"{prefix}.npz", **out)
    print(prefix, path.name, len(t), "points; Vo", round(float(out["v(vo)|lo"].min()), 1), "..", round(float(out["v(vo)|hi"].max()), 1))


def harmonics(prefixes=("g01", "g04")):
    """rms mains-current harmonics 1..40 over the last 5 mains cycles -> figcache/harmonics.json"""
    out = {}
    for n in prefixes:
        m, _ = open_raw(next(p for p in sorted(SIM.glob(n + "*.raw")) if not p.name.endswith(".op.raw")))
        t = np.abs(np.asarray(m["time"]))
        t0 = t[-1] - 0.1
        i0 = np.searchsorted(t, t0 - 1e-4)
        tu = t0 + np.arange(50000) * 2e-6
        spec = np.fft.rfft(np.interp(tu, t[i0:], np.asarray(m["i(rline)"][i0:]))) / 50000 * 2
        out[n] = [float(abs(spec[5 * k]) / 2 ** 0.5) for k in range(1, 41)]
        print(n, "THD %.2f %%" % (100 * np.sqrt(sum(x * x for x in out[n][1:])) / out[n][0]))
    (CACHE / "harmonics.json").write_text(json.dumps(out))


for a in sys.argv[1:]:
    harmonics() if a == "harmonics" else main(a)
