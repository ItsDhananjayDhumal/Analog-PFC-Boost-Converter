"""Input-filter search. Hand model of the differential path:
mains (0.3 ohm + LL) -> CX1 (+ optional R-C damper) -> CM-choke leakage LLK + optional DM choke LDM (optional parallel
damping R) -> CX2 || CBUS (bridge conducting) <- inductor ripple current source.
Scores: worst ripple transfer at 50/100/150 kHz for LL 1-200 uH; filter output impedance peak (stability vs the PFC's
negative input resistance, ~90 ohm at 180 V / 360 W); estimated PF at 100 W (220 and 265 V) and at 360 W (180 V)."""
import numpy as np, itertools
LLK = 10e-6                               # CM-choke leakage: ASSUMED (not on the distributor pages)
LLS = (1e-6, 10e-6, 20e-6, 50e-6, 100e-6, 200e-6)
FS = np.geomspace(1e3, 5e5, 300)
IRIP = 0.63                               # inductor 50 kHz ripple, A rms, inferred from s07/s02 (0.21-0.30 A at transfer 0.34)

def nets(f, LL, CX1, CX2, CB, LDM, RP, CD, RD):
    w = 2 * np.pi * f; Zc = lambda C: 1 / (1j * w * C)
    Zl = 0.3 + 1j * w * LL
    Y1 = 1 / Zc(CX1) + (1 / (RD + Zc(CD)) if CD else 0) + 1 / Zl
    Z1 = 1 / Y1
    Zdm = 1j * w * LDM + 0.05 if LDM else 0
    if LDM and RP:
        Zdm = 1 / (1 / Zdm + 1 / RP)
    Zser = 1j * w * LLK + Zdm
    Zb = Zc(CX2 + CB)
    Zup = Zser + Z1                                     # looking from the bridge towards the mains
    Zout = 1 / (1 / Zup + 1 / Zb)                       # filter output impedance seen by the PFC
    T = Zb / (Zb + Zup) * (Z1 / Zl)                     # ripple fraction reaching the mains
    return abs(T), abs(Zout)

def score(o):
    sw = max(nets(f, LL, **o)[0] for LL in LLS for f in (50e3, 100e3, 150e3))
    tnom = nets(50e3, 20e-6, **o)[0]
    zpk = max(nets(f, LL, **o)[1] for LL in LLS for f in FS)
    ctot = o["CX1"] + o["CX2"] + o["CB"] + o["CD"]
    def pf(V, P, thd):
        i1 = P / 0.95 / V; ic = V * 2 * np.pi * 50 * ctot; ihf = tnom * IRIP
        return P / 0.95 / (V * np.sqrt(i1**2 + ic**2 + (thd * i1) ** 2 + ihf**2))
    return dict(sw=sw, tnom=tnom, zpk=zpk, ctot=ctot, pf220=pf(220, 100, 0.066), pf265=pf(265, 100, 0.08), pf180=pf(180, 360, 0.024))

if __name__ == "__main__":
    res = []
    for CX1, CX2, CB, LDM, RP, (CD, RD) in itertools.product(
            (0.1e-6, 0.22e-6, 0.47e-6), (0, 0.1e-6, 0.22e-6), (0.47e-6, 1e-6),
            (0, 220e-6, 470e-6, 1e-3), (0, 22, 47, 100, 220), ((0, 0), (0.47e-6, 10), (0.47e-6, 22), (1e-6, 10))):
        if RP and not LDM:
            continue
        o = dict(CX1=CX1, CX2=CX2, CB=CB, LDM=LDM, RP=RP, CD=CD, RD=RD)
        s = score(o); res.append((o, s))
    now = dict(CX1=0.47e-6, CX2=0.47e-6, CB=1e-6, LDM=0, RP=0, CD=0, RD=0)
    fmt = lambda o, s: (f"CX1 {o['CX1']*1e6:.2f}u CX2 {o['CX2']*1e6:.2f}u CBUS {o['CB']*1e6:.2f}u LDM {o['LDM']*1e6:4.0f}u "
                        f"Rpar {o['RP']:3.0f} damp {o['CD']*1e6:.2f}u+{o['RD']}R | worst {s['sw']:.3f} nom {s['tnom']:.3f} "
                        f"Zout pk {s['zpk']:5.1f} ohm Ctot {s['ctot']*1e6:.2f}u | PF 100W@220 {s['pf220']:.3f} @265 {s['pf265']:.3f} 360W@180 {s['pf180']:.3f}")
    print("NOW:", fmt(now, score(now)))
    ok = [(o, s) for o, s in res if s["zpk"] < 30]
    ok.sort(key=lambda r: (-min(r[1]["pf220"], r[1]["pf265"]) + 2 * r[1]["sw"]))
    print("best (Zout peak < 30 ohm), ranked by light-load PF and worst-case ripple:")
    for o, s in ok[:15]:
        print(fmt(o, s))
