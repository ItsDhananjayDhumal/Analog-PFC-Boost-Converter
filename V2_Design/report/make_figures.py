"""Figures for REPORT_V2.md -> figs/*.png.  Waveforms come from sim/figcache/*.npz (python figdata.py g01 g04 u01 ...).
All waveforms are simulated."""
import json
import pathlib

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
FIGS, CACHE = HERE / "figs", HERE.parent / "sim" / "figcache"
INK, GREY, GRID = "#1a1a1a", "#5f5f5f", "#e4e4e4"
BLUE, ORANGE, GREEN, RED = "#1f6fc4", "#d9601f", "#22804f", "#b3202c"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8.5, "axes.edgecolor": "#9a9a9a", "axes.labelcolor": INK,
                     "xtick.color": GREY, "ytick.color": GREY, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.axisbelow": True})


def load(name):
    return np.load(CACHE / f"{name}.npz")


def band(ax, d, key, scale=1.0, t=None, color=BLUE, lw=0.7, **kw):
    """draw a min/max-binned signal: the filled band shows switching ripple, a smooth signal looks like a line"""
    x = d["t"] if t is None else t
    ax.fill_between(x, d[key + "|lo"] * scale, d[key + "|hi"] * scale, color=color, lw=lw, **kw)


def mid(d, key):
    return 0.5 * (d[key + "|lo"] + d[key + "|hi"])


def save(fig, name):
    fig.savefig(FIGS / f"{name}.png", dpi=200, bbox_inches="tight", facecolor="white")
    plt.close(fig)


# ---------------------------------------------------------------- architecture
def architecture():
    fig, ax = plt.subplots(figsize=(10.2, 5.0))
    ax.set_xlim(-0.55, 8.6); ax.set_ylim(-0.15, 6.1); ax.axis("off")
    W, H = 0.86, 0.78

    def box(x, y, text, fc="#ffffff", ec=INK, w=W, h=H):
        ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle="round,pad=0,rounding_size=0.05", fc=fc, ec=ec, lw=1.2))
        ax.text(x, y, text, ha="center", va="center", fontsize=6.9, color=INK, linespacing=1.25)

    def arr(pts, color=INK, lw=1.2):
        xs, ys = zip(*pts)
        ax.plot(xs[:-1] + (xs[-1],), ys, color=color, lw=lw, solid_capstyle="butt", zorder=0)
        ax.annotate("", xy=pts[-1], xytext=pts[-2], arrowprops=dict(arrowstyle="-|>", color=color, lw=lw, shrinkA=0, shrinkB=0))

    P, C, X = "#eef3f9", "#eef6f0", "#fbeeee"
    yp, yc, yx, yb = 5.2, 2.75, 1.45, 0.3
    power = ["Mains\n180–265 V", "Fuse, surge,\nEMI filter", "Inrush NTC\n+ relay", "Bridge\nMB3510", "DC choke\n100 µH + film",
             "Inductor\n500 µH", "IRF840 +\nMUR1660CT", "2 × 1000 µF\nin series", "Load\n340–380 V"]
    for k, s in enumerate(power):
        box(k, yp, s, P)
        if k:
            arr([(k - 1 + W / 2, yp), (k - W / 2, yp)], lw=1.8)
    ax.text(-0.45, yp + 0.62, "Power path", fontsize=9, weight="bold", color=BLUE)
    ax.text(-0.45, yc + 0.62, "Control loops", fontsize=9, weight="bold", color=GREEN)
    ax.text(-0.45, yx + 0.02, "Protection", fontsize=9, weight="bold", color=RED)
    box(4, 4.0, "Shunt 0.1 Ω\nin the return", C)
    box(1, yc, "Mains-shape\ndivider", C); box(3, yc, "Multiplier\nAD633", C); box(4, yc, "Current\namplifier", C)
    box(5, yc, "PWM TL494\n50 kHz", C); box(6, yc, "Gate driver\nTLP250H", C)
    box(3, yb, "Voltage\namplifier", C)
    box(5.5, yx, "3 × LM393, own reference:\nover-voltage, over-current,\nbrown-out, 12 V low", X, RED, w=1.82, h=0.86)
    arr([(1, yp - H / 2), (1, yc + H / 2)], GREEN); arr([(1 + W / 2, yc), (3 - W / 2, yc)], GREEN)
    ax.text(2, yc + 0.1, "shape", ha="center", fontsize=7.2, color=GREY)
    arr([(3 + W / 2, yc), (4 - W / 2, yc)], GREEN); arr([(4, 4.0 - H / 2), (4, yc + H / 2)], GREEN)
    ax.plot([4, 4], [yp - H / 2, 4.0 + H / 2], color=INK, lw=1.2, ls=":", zorder=0)
    arr([(4 + W / 2, yc), (5 - W / 2, yc)], GREEN); arr([(5 + W / 2, yc), (6 - W / 2, yc)], GREEN)
    arr([(6, yc + H / 2), (6, yp - H / 2)], GREEN); ax.text(6.07, 4.0, "gate", fontsize=7.2, color=GREY)
    arr([(3, yb + H / 2), (3, yc - H / 2)], GREEN); ax.text(3.07, 1.45, "size of the\ncurrent", fontsize=7.2, color=GREY, va="center")
    arr([(7, yp - H / 2), (7, yb), (3 + W / 2, yb)], GREEN); ax.text(5.5, yb + 0.1, "output voltage, 0.1 % divider", ha="center", fontsize=7.2, color=GREY)
    arr([(7.2, yp - H / 2), (7.2, yx), (5.5 + 0.91, yx)], RED); ax.text(7.27, 3.3, "separate\ndivider", fontsize=7.2, color=GREY)
    arr([(5, yx + 0.43), (5, yc - H / 2)], RED); ax.text(4.93, 2.1, "duty = 0", fontsize=7.2, color=RED, ha="right")
    arr([(6, yx + 0.43), (6, yc - H / 2)], RED); ax.text(6.07, 2.1, "LED off", fontsize=7.2, color=RED)
    save(fig, "fig_architecture")


# ---------------------------------------------------------------- loop responses (hand model, from the part values)
def loops():
    f = np.logspace(0, 5, 6000); s = 2j * np.pi * f
    par = lambda *z: 1 / sum(1 / q for q in z)
    RS, VR, L, TD = 0.1, 3.0, 500e-6, 500e-9
    zi = par(3.3e3 + 1 / (s * 8.2e-9), 1 / (s * 1.8e-9))
    res = {}
    fig, ax = plt.subplots(2, 2, figsize=(9.2, 4.6), sharex="col")
    for vo, col in ((340, ORANGE), (380, BLUE)):
        T = vo * RS / (VR * s * L) * zi / 2.2e3 * np.exp(-s * TD)
        i = np.argmin(abs(np.log(abs(T)))); pm = 180 + np.degrees(np.unwrap(np.angle(T))[i])
        pm = (pm + 180) % 360 - 180
        res[f"I{vo}"] = (f[i], pm)
        w = f > 300
        ax[0, 0].semilogx(f[w], 20 * np.log10(abs(T[w])), color=col, lw=1.6, ls="-" if vo == 380 else "--", label=f"{vo} V output")
        ax[1, 0].semilogx(f[w], np.degrees(np.unwrap(np.angle(T[w]))), color=col, lw=1.6, ls="-" if vo == 380 else "--")
    KS, CO = 18 / 1188, 500e-6
    zv = par(220e3 + 1 / (s * 330e-9), 1 / (s * 27e-9))
    for v, col, ls in ((180, BLUE, "-"), (220, GREEN, "--"), (265, ORANGE, ":")):
        dp = v * v * np.sqrt(2) * KS / (10 * np.sqrt(2))
        T = dp / (s * 360 * CO) * zv / 1.41e6 * 0.93
        i = np.argmin(abs(np.log(abs(T))))
        res[f"V{v}"] = (f[i], 180 + np.degrees(np.angle(T[i])) if np.angle(T[i]) < 0 else np.degrees(np.angle(T[i])) - 180)
        w = f < 300
        ax[0, 1].semilogx(f[w], 20 * np.log10(abs(T[w])), color=col, lw=1.6, ls=ls, label=f"{v} V mains")
        ax[1, 1].semilogx(f[w], np.degrees(np.unwrap(np.angle(T[w]))), color=col, lw=1.6, ls=ls)
    for j, t in enumerate(("Current loop", "Voltage loop")):
        ax[0, j].set_title(t, loc="left", fontsize=9.5, weight="bold"); ax[0, j].axhline(0, color=INK, lw=0.8)
        ax[0, j].set_ylabel("gain (dB)"); ax[1, j].set_ylabel("phase (°)"); ax[1, j].set_xlabel("frequency (Hz)")
        ax[0, j].legend(frameon=False, fontsize=8)
    ax[1, 0].set_ylim(-240, -90); ax[1, 1].set_ylim(-190, -90)
    fig.tight_layout(); save(fig, "fig_loops")
    print("loops (crossover Hz, phase margin deg):", {k: (round(a, 1), round(b, 1)) for k, (a, b) in res.items()})


# ---------------------------------------------------------------- steady state
def steady():
    fig, axs = plt.subplots(3, 2, figsize=(9.6, 5.8), sharex="col")
    for c, (n, title) in enumerate((("g01", "360 W"), ("g04", "100 W"))):
        d = load(n); t = (d["t"] - d["t"][0]) * 1e3; ax = axs[:, c]
        ax[0].set_title(f"220 V mains, 360 V output, {title}", loc="left", fontsize=9.5, weight="bold")
        v = mid(d, "v(ls)") - mid(d, "v(nn)")
        band(ax[0], d, "i(rline)", t=t); ax[0].set_ylabel("mains current (A)")
        k = 3.0 if c == 0 else 1.0
        ax[0].plot(t, v / 311.1 * k * 0.9, color=GREY, lw=0.9, ls="--"); ax[0].set_ylim(-k * 1.12, k * 1.45)
        ax[0].text(0.99, 0.97, "solid: current   dashed: voltage shape", transform=ax[0].transAxes, ha="right", va="top", fontsize=7.5, color=GREY)
        band(ax[1], d, "i(l2)", t=t, color="#a9c8ea"); ax[1].plot(t, mid(d, "v(w)"), color=ORANGE, lw=1.3)
        ax[1].set_ylabel("inductor current (A)"); ax[1].set_ylim(-0.2, 5.0 if c == 0 else 2.7)
        ax[1].text(0.99, 0.97, "band: inductor current with ripple   line: current reference", transform=ax[1].transAxes, ha="right", va="top", fontsize=7.5, color=GREY)
        ax[2].plot(t, mid(d, "v(vo)"), color=GREEN, lw=1.3); ax[2].set_ylabel("output (V)"); ax[2].set_ylim(353, 367)
        ax[2].set_xlabel("time (ms)"); ax[2].set_xlim(0, 40)
    fig.tight_layout(); save(fig, "fig_steady")


def harmonics():
    h = json.loads((CACHE / "harmonics.json").read_text())
    lim = {3: 2.30, 5: 1.14, 7: 0.77, 9: 0.40, 11: 0.33, 13: 0.21, **{n: 2.25 / n for n in range(15, 40, 2)}}
    n = np.arange(3, 40, 2)
    fig, ax = plt.subplots(figsize=(9.2, 2.9))
    ax.bar(n - 0.38, [1e3 * h["g01"][k - 1] for k in n], 0.7, color=BLUE, label="360 W (THD 3.2 %)")
    ax.bar(n + 0.38, [1e3 * h["g04"][k - 1] for k in n], 0.7, color="#f0a878", label="100 W (THD 7.9 %)")
    ax.step(np.r_[n - 1, 40], [1e3 * lim[k] for k in n] + [1e3 * lim[39]], where="post", color=RED, lw=1.6, label="IEC 61000-3-2 Class A limit")
    ax.set_yscale("log"); ax.set_ylim(1, 4000); ax.set_xticks(n); ax.set_xlim(1.8, 40.2)
    ax.set_xlabel("harmonic number (× 50 Hz)"); ax.set_ylabel("rms current (mA, log scale)"); ax.grid(axis="x", visible=False)
    ax.legend(frameon=False, ncols=3, loc="upper right", fontsize=8)
    save(fig, "fig_harmonics")


# ---------------------------------------------------------------- start-up, steps, faults
def startup():
    fig, axs = plt.subplots(3, 1, figsize=(9.2, 5.2), sharex=True)
    d = load("u01"); t = d["t"]
    axs[0].plot(t, mid(d, "v(vo)"), color=GREEN, lw=1.5); axs[0].set_ylabel("output (V)"); axs[0].set_ylim(0, 430)
    axs[0].axhline(360, color=GREY, lw=0.8, ls="--")
    for x, y, s, ha in ((0.12, 180, "capacitors charge\nthrough the NTC", "left"), (1.16, 180, "1.135 s: GO, relay\nshorts the NTC", "left"),
                        (1.74, 180, "1.70 s:\nswitching begins", "left"), (2.42, 180, "2.38 s: within\n1 % of 360 V", "left")):
        axs[0].text(x, y, s, fontsize=7.8, color=INK, ha=ha, va="center")
    for a in axs:
        for x in (1.135, 1.70, 2.38):
            a.axvline(x, color="#b0b0b0", lw=0.8, ls=":")
    band(axs[1], d, "i(rline)", color=BLUE, lw=0.3); axs[1].set_ylabel("mains current (A)")
    axs[2].plot(t, mid(d, "v(ss)"), color=ORANGE, lw=1.5); axs[2].plot(t, mid(d, "v(vea)"), color=BLUE, lw=1.1)
    axs[2].text(2.55, 1.2, "soft-start reference", color=ORANGE, fontsize=8); axs[2].text(2.55, 6.6, "voltage-amplifier output", color=BLUE, fontsize=8)
    axs[2].set_ylabel("control (V)"); axs[2].set_ylim(-1, 10); axs[2].set_xlabel("time after plug-in (s)"); axs[2].set_xlim(0, t[-1])
    fig.tight_layout(); save(fig, "fig_startup")


def steps():
    fig, axs = plt.subplots(2, 2, figsize=(9.6, 4.0), sharex="col", gridspec_kw=dict(height_ratios=[1.5, 1]))
    for c, (n, title, x0, x1, marks) in enumerate((
            ("t01", "220 V mains", 0.25, 1.2, ((0.35, "100 → 360 W"), (0.65, "360 → 100 W"), (0.95, "load removed"))),
            ("t02", "180 V mains (worst case)", 0.12, 0.5, ((0.2, "20 → 360 W"),)))):
        d = load(n); ax = axs[:, c]
        ax[0].plot(d["t"], mid(d, "v(vo)"), color=GREEN, lw=1.4); ax[0].set_ylim(315, 395); ax[0].set_ylabel("output (V)")
        ax[0].axhline(388, color=RED, lw=0.9, ls="--"); ax[0].text(x1, 389, "388 V stop", color=RED, fontsize=7.5, ha="right")
        band(ax[1], d, "i(rline)", color=BLUE, lw=0.3); ax[1].set_ylabel("mains current (A)"); ax[1].set_ylim(-5.5, 5.5)
        for x, s in marks:
            ax[0].text(x + 0.006, 319, s, fontsize=7.8)
            for a in ax:
                a.axvline(x, color="#b0b0b0", lw=0.8, ls=":")
        ax[0].set_title(title, loc="left", fontsize=9.5, weight="bold"); ax[1].set_xlim(x0, x1); ax[1].set_xlabel("time (s)")
    fig.tight_layout(); save(fig, "fig_loadsteps")


def faults():
    fig, axs = plt.subplots(1, 2, figsize=(9.6, 2.9), sharey=True)
    for ax, n, title, x1 in ((axs[0], "t03", "Sense wire opens: 388 V stop holds", 0.6), (axs[1], "t04", "Same fault, 388 V stop disabled: latch trips", 0.6)):
        d = load(n); ax.plot(d["t"], mid(d, "v(vo)"), color=GREEN, lw=1.3)
        for y, s, col in ((388, "388 V stop", ORANGE), (394, "394 V latch", RED), (400, "400 V limit", INK)):
            ax.axhline(y, color=col, lw=0.9, ls="--")
        ax.text(0.245, 401.5, "400 V limit", fontsize=7.5); ax.text(0.245, 395, "394 V latch", fontsize=7.5, color=RED); ax.text(0.245, 384.0, "388 V stop", fontsize=7.5, color=ORANGE)
        ax.axvline(0.3, color="#b0b0b0", lw=0.8, ls=":"); ax.text(0.302, 309, "fault at 0.3 s", fontsize=7.8)
        ax.set_xlim(0.24, min(x1, d["t"][-1])); ax.set_ylim(300, 408); ax.set_title(title, loc="left", fontsize=9.5, weight="bold"); ax.set_xlabel("time (s)")
    axs[0].set_ylabel("output (V)")
    fig.tight_layout(); save(fig, "fig_faults")


def brownout_bringup():
    fig, axs = plt.subplots(1, 2, figsize=(9.6, 2.9))
    d = load("t05"); ax = axs[0]
    v = np.maximum(abs(d["v(ls)|hi"] - d["v(nn)|lo"]), abs(d["v(ls)|lo"] - d["v(nn)|hi"]))
    ax.fill_between(d["t"], 0, v, color="#c9d9ea", lw=0); ax.plot(d["t"], mid(d, "v(vo)"), color=GREEN, lw=1.5)
    ax.text(1.12, 375, "output", color=GREEN, fontsize=8, ha="left"); ax.text(0.6, 60, "mains, rectified\n(150 V rms)", color="#39597a", fontsize=8, ha="center")
    ax.annotate("stops 0.539 s", (0.539, float(np.interp(0.539, d["t"], mid(d, "v(vo)")))), (0.56, 395), fontsize=7.8, arrowprops=dict(arrowstyle="-", color=GREY, lw=0.7))
    ax.annotate("restarts 0.813 s", (0.813, 190), (0.84, 120), fontsize=7.8, arrowprops=dict(arrowstyle="-", color=GREY, lw=0.7))
    ax.set_xlim(0.3, d["t"][-1]); ax.set_ylim(0, 420); ax.set_ylabel("V"); ax.set_xlabel("time (s)")
    ax.set_title("Brown-out: mains 220 → 150 → 220 V", loc="left", fontsize=9.5, weight="bold")
    d = load("b01"); ax = axs[1]; ax.plot(d["t"], mid(d, "v(vo)"), color=GREEN, lw=1.5)
    ax.axhline(151, color=GREY, lw=0.8, ls="--"); ax.set_ylim(0, 180); ax.set_xlim(0, d["t"][-1]); ax.set_xlabel("time after switch-on (s)"); ax.set_ylabel("output (V)")
    ax.text(0.12, 54, "passive charge, about 70 V", fontsize=7.8); ax.text(2.72, 158, "151 V setpoint", fontsize=7.8, color=GREY)
    ax.set_title("Bring-up mode: 72 V DC in", loc="left", fontsize=9.5, weight="bold")
    fig.tight_layout(); save(fig, "fig_brownout_bringup")


if __name__ == "__main__":
    FIGS.mkdir(exist_ok=True)
    for fn in (architecture, loops, steady, harmonics, startup, steps, faults, brownout_bringup):
        fn()
    print("figures:", sorted(p.name for p in FIGS.glob("*.png")))
