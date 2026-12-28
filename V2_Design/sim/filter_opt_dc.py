"""Variant of filter_opt.py with the extra choke on the DC side of the bridge (bridge+ -> LDC -> CBUS node), the
1N5408 bypass diode taken from bridge+ so the inrush / mains-return charging path does NOT go through LDC.
Ripple path: inductor ripple -> CBUS (+ optional R-C damper) -> LDC (|| RP) -> bridge -> CX2 -> LLK -> CX1 || mains."""
import numpy as np, itertools
LLK = 10e-6                                   # ASSUMED CM-choke leakage
LLS = (1e-6, 10e-6, 20e-6, 50e-6, 100e-6, 200e-6)
FS = np.geomspace(1e3, 5e5, 300)
IRIP = 0.63                                   # inductor ripple A rms (inferred from s02/s07)

def nets(f, LL, CX1, CX2, CB, LDC, RP, CD, RD, RLDC=0.1):
    w = 2 * np.pi * f; Zc = lambda C: 1 / (1j * w * C)
    Zl = 0.3 + 1j * w * LL
    Z1 = 1 / (1 / Zc(CX1) + 1 / Zl)                         # CX1 || mains
    Z2 = 1j * w * LLK + Z1                                  # leakage + that
    Z3 = 1 / (1 / Zc(CX2) + 1 / Z2) if CX2 else Z2          # CX2 || that  (bridge conducting)
    Zdc = 1j * w * LDC + RLDC
    if RP:
        Zdc = 1 / (1 / Zdc + 1 / RP)
    Zup = Zdc + Z3
    Yb = 1 / Zc(CB) + (1 / (RD + Zc(CD)) if CD else 0)
    Zb = 1 / Yb
    Zout = 1 / (1 / Zup + Yb)
    I3 = Zb / (Zb + Zup)                                    # ripple share leaving CBUS
    I2 = I3 * (Zc(CX2) / (Zc(CX2) + Z2) if CX2 else 1)      # share past CX2
    T = I2 * Z1 / Zl                                        # share reaching the mains
    return abs(T), abs(Zout)

def score(o):
    sw = max(nets(f, LL, **o)[0] for LL in LLS for f in (50e3, 100e3, 150e3))
    tnom = nets(50e3, 20e-6, **o)[0]
    zpk = max(nets(f, LL, **o)[1] for LL in LLS for f in FS)
    ctot = o["CX1"] + o["CX2"] + o["CB"] + o["CD"]
    def pf(V, P, thd):
        i1 = P / 0.95 / V; ic = V * 2 * np.pi * 50 * ctot; ihf = tnom * IRIP
        return P / 0.95 / (V * np.sqrt(i1**2 + ic**2 + (thd * i1) ** 2 + ihf**2))
    return dict(sw=sw, tnom=tnom, zpk=zpk, ctot=ctot, pf220=pf(220, 100, 0.066), pf265=pf(265, 100, 0.08),
                pf220f=pf(220, 360, 0.031), pf180=pf(180, 360, 0.024))

fmt = lambda o, s: (f"CX1 {o['CX1']*1e6:.2f} CX2 {o['CX2']*1e6:.2f} CB {o['CB']*1e6:.2f} LDC {o['LDC']*1e6:3.0f}u Rp {o['RP']:3.0f} "
                    f"damp {o['CD']*1e6:.1f}+{o['RD']} | worst {s['sw']:.3f} nom {s['tnom']:.3f} Zpk {s['zpk']:5.1f} C {s['ctot']*1e6:.2f} | "
                    f"PF100W {s['pf220']:.3f}/{s['pf265']:.3f} PF360W {s['pf220f']:.3f}/{s['pf180']:.3f}")

if __name__ == "__main__":
    res = []
    for CX1, CX2, CB, LDC, RP, (CD, RD) in itertools.product(
            (0.1e-6, 0.22e-6, 0.47e-6), (0, 0.1e-6, 0.22e-6, 0.47e-6), (0.47e-6, 1e-6, 2.2e-6), (47e-6, 100e-6, 150e-6, 220e-6),
            (0, 10, 22, 47, 100), ((0, 0), (1e-6, 4.7), (1e-6, 10), (2.2e-6, 4.7), (2.2e-6, 10))):
        o = dict(CX1=CX1, CX2=CX2, CB=CB, LDC=LDC, RP=RP, CD=CD, RD=RD)
        res.append((o, score(o)))
    now = dict(CX1=0.47e-6, CX2=0.47e-6, CB=1e-6, LDC=1e-9, RP=0, CD=0, RD=0)
    print("NOW (no choke):", fmt(now, score(now)))
    for lim_z, ldc in [(45, 100e-6), (45, None), (30, None)]:
        ok = [r for r in res if r[1]["zpk"] < lim_z and (ldc is None or r[0]["LDC"] == ldc)]
        ok.sort(key=lambda r: -(min(r[1]["pf220"], r[1]["pf265"]) + r[1]["pf220f"]) + 1.0 * r[1]["sw"])
        print(f"--- Zout peak < {lim_z} ohm{', LDC 100 uH' if ldc else ''}:")
        for o, s in ok[:6]:
            print(fmt(o, s))
