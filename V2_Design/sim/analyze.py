"""Evaluate every finished case: print its metrics and draw one PNG per case (make_tables.py writes them to results/*.csv).
Usage: python analyze.py [name-prefix ...]
All numbers are from the switching LTspice model (gen.py); they are simulated, not measured."""
import sys, pathlib, numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from rawread import read_raw
import cases, gen

HERE = pathlib.Path(__file__).parent
TXT, TXT2, GRID = "#191919", "#666666", "#e6e6e6"
S1, S2, S3 = "#257de0", "#f47230", "#2a9d63"
PLOT = True                                                             # make_tables.py sets this to False: numbers only
# IEC 61000-3-2 Class A limits, rms A (odd harmonics 3..39; even 2..40)
IEC = {3: 2.30, 5: 1.14, 7: 0.77, 9: 0.40, 11: 0.33, 13: 0.21}
for n in range(15, 40, 2):
    IEC[n] = 0.15 * 15 / n
IEC.update({2: 1.08, 4: 0.43, 6: 0.30})
for n in range(8, 41, 2):
    IEC[n] = 0.23 * 8 / n


def style(ax, yl):
    ax.set_ylabel(yl, color=TXT2, fontsize=8)
    ax.grid(color=GRID, lw=0.6)
    ax.tick_params(colors=TXT2, labelsize=7)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color("#bbbbbb")


def uni(t, y, t0, t1, fs=500e3):
    tu = np.arange(t0, t1, 1 / fs)
    return tu, np.interp(tu, t, y)


def line_metrics(d, t0, t1):
    t = d["time"]
    n = int(round((t1 - t0) * 50)); t1 = t0 + n / 50
    tu, v = uni(t, d["v(ls)"] - d["v(nn)"], t0, t1)
    _, i = uni(t, d["i(rline)"], t0, t1)
    P = np.mean(v * i)
    irms = np.sqrt(np.mean(i**2))
    pf = P / (np.sqrt(np.mean(v**2)) * irms)
    I = np.fft.rfft(i) / len(i) * 2
    h = np.array([abs(I[n * k]) / np.sqrt(2) for k in range(1, 41)])
    thd = np.sqrt(np.sum(h[1:] ** 2)) / h[0]
    worst = max(((k, h[k - 1] / IEC[k]) for k in range(2, 41)), key=lambda x: x[1])
    irms_lf = np.sqrt(np.sum(np.abs(I[: n * 40 + 1]) ** 2) / 2)          # mains current below 2 kHz only
    ihf = np.sqrt(max(irms**2 - irms_lf**2, 0))                         # switching-frequency current in the mains
    pf_lf = P / (np.sqrt(np.mean(v**2)) * irms_lf)
    return dict(P=P, pf=pf, thd=thd, irms=irms, h=h, iec_worst=worst, pf_lf=pf_lf, ihf=ihf)


def steady(name, d, c):
    t = d["time"]; t1 = t[-1]; t0 = t1 - 0.1
    m = line_metrics(d, t0, t1)
    tu, vo = uni(t, d["v(vo)"], t0, t1)
    _, ib = uni(t, d["i(bload)"], t0, t1)
    pout = np.mean(vo * ib)
    w = (t >= t0)
    il = d["i(l2)"][w]
    # duty per switching period from the gate, and its period-to-period alternation (subharmonic check)
    tg, g = uni(t, d["v(gate)"], t0, t1, fs=10e6)
    g = g[: len(g) // 200 * 200]
    on = (g > 6).reshape(-1, 200).mean(axis=1)                  # 200 samples = 20 us
    alt = np.sqrt(np.mean((on[1:-1] - 0.5 * (on[:-2] + on[2:])) ** 2))
    fault_low = np.mean(d["v(fault_n)"][w] < 2.5)
    r = dict(case=name, Vin=c.get("VRMS"), Pin=m["P"], Pout=pout, eff=pout / m["P"], PF=m["pf"], THD=100 * m["thd"],
             Irms=m["irms"], IEC=m["iec_worst"], PF_lf=m["pf_lf"], Ihf=m["ihf"], Vo=np.mean(vo), Vopp=np.ptp(vo), VEA=np.mean(d["v(vea)"][w]),
             ILpk=il.max(), alt=100 * alt, fault=100 * fault_low, latch=d["v(latch)"][w].min())
    for k, rk, nm in (("i(rdb)", "RDB", "P_Rdb"), ("i(rpdc)", "RPDC", "P_Rpdc")):
        if k in d:
            _, ik = uni(t, d[k], t0, t1)
            r[nm] = np.mean(ik**2) * c.get(rk, gen.DEFAULTS[rk])
    if "i(ldc)" in d:
        _, ik = uni(t, d["i(ldc)"], t0, t1)
        r["Ildc_rms"], r["Ildc_pk"] = np.sqrt(np.mean(ik**2)), d["i(ldc)"][w].max()
    if not PLOT:
        return r
    # plot: one 50 Hz cycle
    fig, ax = plt.subplots(3, 1, figsize=(9, 6), sharex=True)
    tc = t1 - 0.02; k = t >= tc
    ax[0].plot((t[k] - tc) * 1e3, d["i(l2)"][k], color="#b8d4f3", lw=0.4, label="inductor current")
    ax[0].plot((t[k] - tc) * 1e3, d["w"][k] if "w" in d else d["v(w)"][k], color=S2, lw=1.1, label="current reference (1 A/V)")
    style(ax[0], "A"); ax[0].legend(frameon=False, fontsize=7, labelcolor=TXT, loc="upper right")
    v = d["v(ls)"][k] - d["v(nn)"][k]
    ax[1].plot((t[k] - tc) * 1e3, d["i(rline)"][k], color=S1, lw=1.0, label="mains current (A)")
    ax[1].plot((t[k] - tc) * 1e3, v / np.max(np.abs(v)) * np.max(np.abs(d["i(rline)"][k])), color=TXT2, lw=0.8,
               ls="--", label="mains voltage (scaled)")
    style(ax[1], "A"); ax[1].legend(frameon=False, fontsize=7, labelcolor=TXT, loc="upper right")
    ax[2].plot((t[k] - tc) * 1e3, d["v(vo)"][k], color=S3, lw=1.0)
    style(ax[2], "output (V)"); ax[2].set_xlabel("time within the last 50 Hz cycle (ms)", color=TXT2, fontsize=8)
    ax[0].set_title(f"{name}: PF {r['PF']:.3f}, THD {r['THD']:.1f} %, Vo {r['Vo']:.1f} V, Pout {pout:.0f} W "
                    f"(simulated)", color=TXT, fontsize=9, loc="left")
    fig.tight_layout(); fig.savefig(HERE / f"{name}.png", dpi=90); plt.close(fig)
    return r


def plot_transient(name, d):
    t = d["time"]
    keys = [("v(vo)", "output (V)", S3), ("v(vea)", "voltage amp (V)", S1), ("i(rline)", "mains current (A)", S1),
            ("v(go)", "GO (V)", S2), ("v(latch)", "latch line (V)", S2), ("v(ss)", "soft start (V)", S1)]
    if "i(rntc)" in d:
        keys.insert(3, ("i(rntc)", "NTC current (A)", S2))
    keys = [k for k in keys if k[0] in d]
    fig, ax = plt.subplots(len(keys), 1, figsize=(9, 1.45 * len(keys) + 0.6), sharex=True)
    step = max(1, len(t) // 400000)
    for a, (k, lab, col) in zip(ax, keys):
        a.plot(t[::step], d[k][::step], color=col, lw=0.6)
        style(a, lab)
    ax[-1].set_xlabel("time (s)", color=TXT2, fontsize=8)
    ax[0].set_title(f"{name} (simulated)", color=TXT, fontsize=9, loc="left")
    fig.tight_layout(); fig.savefig(HERE / f"{name}.png", dpi=90); plt.close(fig)


def transient(name, d, c):
    t = d["time"]
    if PLOT:
        plot_transient(name, d)
    up = t > 0.1                                                        # rails are up (start-up runs: 12 V at 30 ms)
    out = dict(case=name, Vo_max=d["v(vo)"].max(), latch_min=d["v(latch)"][up].min(),
               Vo_end=np.mean(d["v(vo)"][t > t[-1] - 0.04]))
    st = t > 0.05
    out["Vo_min_after_50ms"] = d["v(vo)"][st].min()
    if "i(rline)" in d:
        out["Iline_pk"] = np.abs(d["i(rline)"]).max()
    if "i(l2)" in d:
        out["IL_pk"] = d["i(l2)"].max()
    if "v(go)" in d:
        hi = t[d["v(go)"] > 6]
        out["GO_first_high"] = hi[0] if len(hi) else None
        lo = t[(d["v(go)"] < 6) & (t > 0.1)]
        out["GO_low_times"] = (lo[0], lo[-1]) if len(lo) else None
    if "i(srel)" in d:
        out["Irelay_pk"] = np.abs(d["i(srel)"]).max()
        out["Intc_pk"] = np.abs(d["i(rntc)"]).max()
    if "v(ss)" in d:
        out["ss_end"] = d["v(ss)"][-1]
    line = c.get("LINE") or []
    zeros = [tt for tt, v in line if v == 0]
    if zeros:                                                          # dropout case: behaviour after mains returns
        tr = max(zeros); after = t > tr
        out["t_return"] = tr
        out["Vo_before_return"] = np.interp(tr, t, d["v(vo)"])
        out["Vo_max_after_return"] = d["v(vo)"][after].max()
        wr = (t > tr) & (t < tr + 0.05)
        out["Iline_pk_return"] = np.abs(d["i(rline)"][wr]).max()
        out["I2t_return"] = np.trapezoid(d["i(rline)"][wr] ** 2, t[wr])
    # mains quality in the final 0.1 s (if the line is AC and running)
    if c.get("DC") is None and t[-1] > 0.3:
        mm = line_metrics(d, t[-1] - 0.1, t[-1])
        out["PF_end"], out["THD_end"] = mm["pf"], 100 * mm["thd"]
    return out


def main():
    pref = sys.argv[1:]
    rows_s, rows_t = [], []
    for name, c in cases.CASES.items():
        if pref and not any(name.startswith(x) for x in pref):
            continue
        raw = HERE / f"{name}.raw"; log = HERE / f"{name}.log"
        if (not raw.exists() or not log.exists() or "Total elapsed" not in log.read_text(errors="ignore")
                or log.stat().st_mtime < raw.stat().st_mtime - 5):          # log older than raw = still running
            print(f"{name}: not finished"); continue
        d = read_raw(raw)
        if name[0] in "sxfg":
            r = steady(name, d, c); rows_s.append(r)
            print(f"{name}: PF {r['PF']:.4f} (<2kHz {r['PF_lf']:.4f}, HF {r['Ihf']:.3f} A) THD {r['THD']:.2f}% Vo {r['Vo']:.1f} pp {r['Vopp']:.1f} Pout {r['Pout']:.0f} "
                  f"eff {r['eff']:.3f} ILpk {r['ILpk']:.2f} VEA {r['VEA']:.2f} alt {r['alt']:.2f}% fault {r['fault']:.2f}% "
                  f"IEC worst H{r['IEC'][0]} at {100*r['IEC'][1]:.0f}% of limit latch {r['latch']:.1f}"
                  + "".join(f" {k} {r[k]:.3f}" for k in ("P_Rdb", "P_Rpdc", "Ildc_rms", "Ildc_pk") if k in r))
        else:
            r = transient(name, d, c); rows_t.append(r)
            print(name, {k: (round(v, 3) if isinstance(v, float) else v) for k, v in r.items() if k != "case"})
    return rows_s, rows_t


if __name__ == "__main__":
    main()
