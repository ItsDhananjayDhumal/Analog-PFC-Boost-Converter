"""V2 PFC: semiconductor losses and heatsink sizing (estimate).

Power stage: MB3510 bridge -> 500 uH boost inductor (from the second prototype) -> IRF840 + MUR1660CT -> 2 x 1000 uF.
Run:  python loss_calc.py

Datasheet values used (source in brackets):
  IRF840   RDS(on) 0.85 ohm max @ VGS 10 V, 25 C; Qg 63 / Qgs 9.3 / Qgd 32 nC max; RthJC 1.0 C/W; Tj max 150 C
           (Vishay IRF840/SiHF840 doc 91070 product summary)
  MUR1660CT VF 1.20 V max @ 8 A, 150 C; 1.50 V @ 8 A, 25 C; trr 60 ns max @ IF 1 A, 50 A/us; RthJC 2.0 C/W per leg;
           Tj max 175 C   (onsemi MUR1620CT/D Rev. 9, Jan 2025)
  MB3510   VF 1.1 V max per element @ 17.5 A; RthJC 1.4-2.2 C/W depending on maker (Rectron / DC Components)

ASSUMPTIONS (not datasheet numbers; marked so they can be replaced by measurements):
  A1 RDS(on) at hot junction = 2.0 x the 25 C max (typical 500 V planar MOSFET curve; to confirm on Fig. 4).
  A2 Gate loop: TLP250H from 12 V, Rg 10 ohm + ~2 ohm driver/internal = 12 ohm; Miller plateau 5.5 V.
  A3 MUR1660CT recovered charge at hot junction and fast di/dt: Qrr = 150 nC (datasheet gives trr only).
     The MOSFET absorbs ~Vo*Qrr per hard turn-on; the diode ~Vo*Qrr/4.
  A4 IRF840 effective output capacitance 100 pF (energy lost at every turn-on).
  A5 Diode/bridge forward drop at the real (few-A) current: 1.0 V.
  A6 Efficiency 0.93 for the input-current calculation.
"""
import numpy as np

RDS25, HOT = 0.85, 2.0
QGS2, QGD = 9.3e-9 / 2, 32e-9          # charge from Vth to plateau taken as half of Qgs
VDRV, RG, VPL = 12.0, 12.0, 5.5
QRR, COSS, VF = 150e-9, 100e-12, 1.0
EFF = 0.93


def losses(vrms, vo, po, L, fsw, n=4000):
    pin = po / EFF
    ipk = np.sqrt(2) * pin / vrms
    th = (np.arange(n) + 0.5) / n * np.pi       # half mains cycle
    vin = np.sqrt(2) * vrms * np.sin(th)
    iavg = ipk * np.sin(th)                     # local average inductor current
    d = np.clip(1 - vin / vo, 0, 1)             # CCM duty
    di = vin * d / (L * fsw)                    # peak-to-peak ripple
    ccm = iavg > di / 2
    ion = np.where(ccm, iavg - di / 2, 0.0)     # current at turn-on (0 in DCM)
    ioff = np.where(ccm, iavg + di / 2, np.sqrt(2 * iavg * di))  # DCM peak, rough
    # MOSFET rms^2 over each switching period (trapezoid in CCM)
    i2 = np.where(ccm, d * (iavg**2 + di**2 / 12), d * ioff**2 / 3)
    p_cond = RDS25 * HOT * i2.mean()
    ig_on, ig_off = (VDRV - VPL) / RG, VPL / RG
    t_on = QGS2 / ((VDRV - 4.5) / RG) + QGD / ig_on
    t_off = QGD / ig_off + QGS2 / (4.5 / RG)
    e_sw = 0.5 * vo * (ion * t_on + ioff * t_off)
    e_rr = np.where(ion > 0, vo * QRR, 0.0)
    e_oss = 0.5 * COSS * vo**2
    p_sw = fsw * (e_sw.mean() + e_rr.mean() + e_oss)
    # diode: average current = output current
    p_diode = VF * po / vo + fsw * (vo * QRR / 4) * (ion > 0).mean()
    # bridge: two elements carry the line current
    iin_avg = (2 * np.sqrt(2) / np.pi) * pin / vrms
    p_bridge = 2 * VF * iin_avg
    return dict(ipk_L=float((iavg + np.where(ccm, di / 2, 0)).max()), p_mos_cond=p_cond,
                p_mos_sw=p_sw, p_mos=p_cond + p_sw, p_diode=p_diode, p_bridge=p_bridge)


def heatsink(p_mos, p_d, p_b, t_amb=40.0, tj_mos_max=110.0, rcs=1.5):
    """Common heatsink; MOSFET and diode on insulating pads (RthCS ~1.5 C/W with silicone pad, assumption)."""
    t_hs_max = tj_mos_max - p_mos * (1.0 + rcs)
    return t_hs_max, (t_hs_max - t_amb) / (p_mos + p_d + p_b)


if __name__ == "__main__":
    print("L = 500 uH, Po = 360 W")
    for fsw in (50e3, 65e3, 100e3):
        for vrms, vo in ((180, 380), (180, 360), (220, 360), (265, 380)):
            r = losses(vrms, vo, 360, 500e-6, fsw)
            ths, rsa = heatsink(r["p_mos"], r["p_diode"], r["p_bridge"])
            print(f"fsw {fsw/1e3:5.0f} kHz  Vin {vrms} V  Vo {vo} V | L peak {r['ipk_L']:.2f} A | "
                  f"MOSFET {r['p_mos_cond']:.1f}+{r['p_mos_sw']:.1f}={r['p_mos']:.1f} W  diode {r['p_diode']:.1f} W  "
                  f"bridge {r['p_bridge']:.1f} W  total {r['p_mos']+r['p_diode']+r['p_bridge']:.1f} W | "
                  f"heatsink <= {ths:.0f} C -> Rsa <= {rsa:.2f} C/W")
        print()
