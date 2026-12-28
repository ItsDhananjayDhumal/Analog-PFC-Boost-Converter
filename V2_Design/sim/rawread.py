import pathlib, numpy as np

def read_raw(path):
    b = pathlib.Path(path).read_bytes()
    key = "Binary:\n".encode("utf-16-le")
    i = b.find(key)
    hdr = b[:i].decode("utf-16-le"); data = b[i + len(key):]
    h, names, lines = {}, [], hdr.splitlines()
    for k, ln in enumerate(lines):
        if ln.startswith("Variables:"):
            names = [v.split()[1] for v in lines[k + 1:] if len(v.split()) >= 3]
            break
        if ":" in ln:
            a, c = ln.split(":", 1); h[a.strip()] = c.strip()
    nv, npt = int(h["No. Variables"]), int(h["No. Points"])
    if "double" in h.get("Flags", ""):
        arr = np.frombuffer(data, dtype="<f8", count=nv * npt).reshape(npt, nv)
        cols = {n: arr[:, j].copy() for j, n in enumerate(names)}
    else:
        dt = np.dtype([("t", "<f8")] + [(f"v{j}", "<f4") for j in range(1, nv)])
        rec = np.frombuffer(data, dtype=dt, count=npt)
        cols = {names[0]: rec["t"].copy()}
        for j in range(1, nv):
            cols[names[j]] = rec[f"v{j}"].astype(float)
    cols[names[0]] = np.abs(cols[names[0]])
    return {k.lower(): v for k, v in cols.items()}

def pf_thd(t, v, i, t0, t1, f0=50.0, nh=40, fs=200e3):
    n = int(round((t1 - t0) * f0)); t1 = t0 + n / f0
    tu = np.arange(t0, t1, 1 / fs)
    vu, iu = np.interp(tu, t, v), np.interp(tu, t, i)
    I = np.fft.rfft(iu) / len(iu) * 2
    h = np.array([abs(I[n * k]) / np.sqrt(2) for k in range(1, nh + 1)])
    P = np.mean(vu * iu)
    pf = P / (np.sqrt(np.mean(vu**2)) * np.sqrt(np.mean(iu**2)))
    return pf, np.sqrt(np.sum(h[1:]**2)) / h[0], h, P
