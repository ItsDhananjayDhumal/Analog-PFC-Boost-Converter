"""V2 PFC: every control-side value, computed from the decisions and datasheet numbers below.
Run: python design_calc.py   (prints a report; the design report quotes these results)

Specification: 180-265 Vrms, 340-380 V out (360 default), 360 W, 50 kHz, L = 500 uH, Co = 500 uF.
Datasheet numbers used:
  TL494 (TI SLVS074J): f = 1/(RT*CT) single-ended; ramp 0->3 V; DTC: 0 V -> max duty (~97 %), 3.3 V -> zero duty;
        PWM comparator response 400 ns; source-follower output saturation 1.65 typ / 2.5 V max at 200 mA.
  TL431 (TI SLVS543): Vref 2.470 / 2.495 / 2.520 V (standard grade); A grade 1 %, B grade 0.5 %.
  AD633 (ADI): W = (X1-X2)(Y1-Y2)/10 V + Z; X, Y operating range +-10 V; output offset +-50 mV max; supplies +-8..18 V.
  TLP250H (Toshiba, local PDF): LED VF 1.4 / 1.57 / 1.8 V at 10 mA; IFLH 5 mA max; recommended IF 6.5-10 mA;
        VCC 10-30 V; internal UVLO+ 7.5 / 8.7 / 9.5 V.
  MPE-1215 (Multicomp): +-15 V, +-34 mA max, input 10.8-13.2 V.
"""
import numpy as np

VREF = 2.495          # TL431 typical
VREF_LO, VREF_HI = 2.470, 2.520
PO, EFF, FSW, L, LMIN, CO = 360.0, 0.93, 50e3, 500e-6, 400e-6, 500e-6
RS = 0.1              # shunt
VRAMP = 3.0           # TL494 DTC/PWM span


def par(a, b):
    return a * b / (a + b)


def head(t):
    print("\n" + t + "\n" + "-" * len(t))


# ---------------- 1. output-voltage sense and setpoint ----------------
head("1. Output sense divider and setpoint")
RTOP = 3 * 470e3
RB_FIX, RB_TRIM = 9.1e3 + 220, 1e3
vo = lambda rb, vr=VREF: vr * (1 + RTOP / rb)
print(f"Rtop = 3 x 470k = {RTOP/1e6:.2f} Mohm; Rbottom = 9.1k + 220 + 1k trimmer")
print(f"setpoint range: {vo(RB_FIX+RB_TRIM):.1f} V (trimmer max) .. {vo(RB_FIX):.1f} V (trimmer min)")
for tgt in (340, 360, 380):
    rb = VREF * RTOP / (tgt - VREF)
    print(f"  {tgt} V needs Rbottom = {rb/1e3:.2f} k -> trimmer at {(rb-RB_FIX)/1e3:.2f} k")
RB360 = VREF * RTOP / (360 - VREF)
RJ = 2 * 499e3
print(f"bring-up jumper JP1 (2 x 499k across Rtop): Vo = {VREF*(1+par(RTOP,RJ)/RB360):.0f} V (trimmer at the 360 V position)")
print(f"divider power at 380 V: {380**2/RTOP*1e3:.0f} mW total, {380/3:.0f} V across each 470k")

# ---------------- 2. OVP divider ----------------
head("2. Over-voltage divider (separate from the regulation divider)")
RX, RY = 196.0, 8.87e3 + 118.0      # E96 values, 0.1 % thin film
RR_H, RH_H = 4.7e3, 750e3           # dynamic-OVP hysteresis: REF2 -> 4.7k -> (+), 750k from output (5 V pull-up)
SHIFT = (5.0 - VREF) * RR_H / (RR_H + RH_H)   # (+) input sits this much above REF2 while running
TOT = RTOP + RX + RY
VDYN, VLAT = VREF * TOT / (RX + RY), VREF * TOT / RY
VDYN = (VREF + SHIFT) * TOT / (RX + RY)
VREL = VREF * RH_H / (RR_H + RH_H) * TOT / (RX + RY)
print(f"Rtop 3 x 470k, Rx = 196 ohm, Ry = 8.87k + 118 ohm (all 0.1 %); separate TL431B reference")
print(f"dynamic OVP (stop switching) at {VDYN:.1f} V, restarts at {VREL:.1f} V; latched OVP at {VLAT:.1f} V")


def spread(k_name, tol_r, vr_lo, vr_hi, voff=0.005):
    k = RX + RY if k_name == "dyn" else RY
    sh = SHIFT if k_name == "dyn" else 0.0
    rest = TOT - k
    hi = (vr_hi + sh + voff) * (RTOP * (1 + tol_r) + (rest - RTOP) * (1 + tol_r) + k * (1 - tol_r)) / (k * (1 - tol_r))
    lo = (vr_lo + sh - voff) * (RTOP * (1 - tol_r) + (rest - RTOP) * (1 - tol_r) + k * (1 + tol_r)) / (k * (1 + tol_r))
    return lo, hi


for label, tol, lo_, hi_ in (("1 % resistors + standard TL431", 0.01, VREF_LO, VREF_HI),
                             ("0.1 % resistors + TL431B (0.5 %)", 0.001, VREF * 0.995, VREF * 1.005)):
    d, l = spread("dyn", tol, lo_, hi_), spread("lat", tol, lo_, hi_)
    print(f"  {label}: dynamic {d[0]:.0f}..{d[1]:.0f} V, latched {l[0]:.0f}..{l[1]:.0f} V (comparator offset 5 mV assumed)")

# ---------------- 3. mains-shape (|sin|) divider ----------------
head("3. Mains-shape divider (|sin| for the multiplier)")
RS_TOP, RS_BOT = 3 * 390e3, 18e3
KS = RS_BOT / (RS_TOP + RS_BOT)
for v in (180, 220, 265):
    print(f"  {v} Vrms: |sin| peak = {v*np.sqrt(2)*KS:.2f} V")
CS = 1 / (2 * np.pi * par(RS_TOP, RS_BOT) * 5e3)
print(f"filter cap across 18k for a 5 kHz corner: {CS*1e9:.2f} nF -> 2.2 nF (phase lag at 50 Hz: {np.degrees(np.arctan(50/(1/(2*np.pi*par(RS_TOP,RS_BOT)*2.2e-9)))):.2f} deg)")

# ---------------- 4. multiplier and power limit ----------------
head("4. Multiplier scaling, VEA clamp and power limit")
VEA_MAX = VREF + 6.8 + 0.6
print(f"voltage-amp clamp: 6.8 V zener + diode above Vref -> VEA max = {VEA_MAX:.1f} V (AD633 X input limit 10 V)")
print("current scale: Rmo = 22k from W, Rci = 2.2k from shunt -> I = W x Rci/(Rmo x Rs) = 1.00 A per volt of W")
for v in (180, 220, 265):
    vs = v * np.sqrt(2) * KS
    wmax = VEA_MAX * vs / 10
    pmax = v * wmax / np.sqrt(2) * EFF
    need = np.sqrt(2) * PO / EFF / v
    vea_full = need * 10 / vs
    print(f"  {v} Vrms: W max {wmax:.2f} V -> loop power limit ~{pmax:.0f} W (needs {need:.2f} A peak for 360 W, VEA = {vea_full:.2f} V)")

# ---------------- 5. current loop ----------------
head("5. Current loop (average current mode)")
VO_MAX = 380
gca_max = VRAMP * FSW * LMIN / (VO_MAX * RS)
RF = 3.3e3
GCA = RF / 2.2e3
fci = VO_MAX * RS * GCA / (VRAMP * 2 * np.pi * L)
CZ = 1 / (2 * np.pi * RF * fci)
CP = 1 / (2 * np.pi * RF * FSW / 2)
print(f"max current-amp gain (inductor down-slope <= ramp slope, L = {LMIN*1e6:.0f} uH worst): {gca_max:.2f}")
print(f"Rf = 3.3k -> gain {GCA:.2f}; crossover {fci/1e3:.1f} kHz (at 380 V, 500 uH)")
print(f"zero at crossover: Cz = {CZ*1e9:.1f} nF -> 8.2 nF; pole at fs/2: Cp = {CP*1e9:.2f} nF -> 1.8 nF")
for vo_ in (340, 360, 380):
    print(f"  crossover at {vo_} V: {vo_*RS*GCA/(VRAMP*2*np.pi*L)/1e3:.1f} kHz")

# ---------------- 6. voltage loop ----------------
head("6. Voltage loop")
RZ, CZV, CPV = 220e3, 330e-9, 27e-9
ripple = PO / (2 * np.pi * 100 * CO * 360)
print(f"100 Hz output ripple at 360 W: {ripple:.2f} V peak")


def zf(f):
    s = 2j * np.pi * f
    return 1 / (1 / (RZ + 1 / (s * CZV)) + s * CPV)


g100 = abs(zf(100)) / RTOP
for v in (180, 220, 265):
    vs = v * np.sqrt(2) * KS
    dpdv = v * vs / (10 * np.sqrt(2))
    vea = np.sqrt(2) * PO / EFF / v * 10 / vs
    f = np.logspace(-1, 3, 40000)
    T = dpdv / (2j * np.pi * f * 360 * CO) * zf(f) / RTOP * EFF
    i = np.argmin(abs(abs(T) - 1))
    pm = 180 + np.degrees(np.angle(T[i]))
    m = g100 * ripple / vea
    dip = PO / (2 * np.pi * f[i] * CO * 360)
    print(f"  {v} Vrms: dP/dVEA {dpdv:.0f} W/V, crossover {f[i]:.1f} Hz, phase margin {pm:.0f} deg, "
          f"VEA ripple {100*m:.1f} % -> 3rd harmonic ~{50*m:.1f} %, 0->360 W step dip ~{dip:.0f} V")
print(f"error-amp gain at 100 Hz: {g100:.4f}")

# ---------------- 7. protection thresholds ----------------
head("7. Protection thresholds")
R1, R2 = 2.4e3, 10e3
print(f"OCP (cycle-by-cycle): trips when Rs*I > Vref*R1/R2 = {VREF*R1/R2:.3f} V -> {VREF*R1/R2/RS:.2f} A "
      f"(normal worst-case peak 4.72 A); blanking RC = {par(R1,R2)*100e-12*1e9:.0f} ns with 100 pF")
# brown-out: precision peak detector on |sin|, divider RP1/RP2, hysteresis resistor RHB from a 5 V pull-up output
RP1, RP2, RHB = 91e3, 270e3, 2.2e6   # divider is also the hold bleed (no separate 1 Mohm): tau = 1 uF x 361k = 0.36 s
kb = RP2 / (RP1 + RP2)
rth = par(RP1, RP2)
vth_on = VREF * (rth + RHB) / RHB                       # output low (stopped): needs this to restart
vth_off = (VREF * (rth + RHB) - 5.0 * rth) / RHB        # output high (running): trips below this
f = lambda vth: (vth / kb / KS + 0.7) / np.sqrt(2)          # +0.7 V: 1N4007 sense diode
print(f"brown-out (peak detector 1 uF, 91k/270k divider = only bleed, 2.2 Mohm hysteresis): stops below {f(vth_off):.0f} Vrms, restarts above {f(vth_on):.0f} Vrms; "
      f"hold droop between 100 Hz peaks {100*(1-np.exp(-0.01/(1e-6*(RP1+RP2)))):.1f} %")
RU1, RU2 = 33e3, 10e3
print(f"12 V under-voltage: trips below {VREF*(RU1+RU2)/RU2:.2f} V (TLP250H's own UVLO: 7.5-9.5 V)")

# ---------------- 8. TL494, gate drive ----------------
head("8. TL494 oscillator and TLP250H drive")
RT, CT = 9.1e3, 2.2e-9
print(f"RT 9.1k (1 %), CT 2.2 nF (C0G/film): f = {1/(RT*CT)/1e3:.1f} kHz")
for vsat, vf in ((2.5, 1.8), (1.65, 1.57), (1.0, 1.4)):
    print(f"  LED current with 1k from E1/E2 (sat {vsat} V, VF {vf} V): {(12-vsat-vf)/1e3*1e3:.1f} mA")
print(f"gate peak current, 12 V through 10 ohm: {12/10:.1f} A (TLP250H recommended +-2.0 A)")

# ---------------- 9. power-side passives ----------------
head("9. Power-side passives")
print(f"shunt loss at 2.15 A rms: {2.15**2*RS:.2f} W -> 0.1 ohm 3 W or more")
print(f"series-cap balancing: 100k per cap -> {180**2/100e3:.2f} W each, discharge 380 V -> 50 V in {200e3*CO*np.log(380/50):.0f} s")
VPK = 265 * np.sqrt(2)
print(f"inrush with 10 ohm NTC at 265 Vrms: {VPK/10:.1f} A peak; energy into NTC = 0.5 C V^2 = {0.5*CO*VPK**2:.0f} J")
print(f"fuse I2t of the inrush: {(VPK/10)**2*10*CO/2:.1f} A^2 s")
print(f"X-cap bleed (CX1 0.1 uF X2, RB1 + RB2 = 2 x 330k; changed 2026-12-23): tau = {660e3*0.1e-6*1e3:.0f} ms")
