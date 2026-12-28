"""Simulation cases. VEA0 = expected steady voltage-amp output (used only as an initial condition).
Operating points: RL = Vo^2 / P.  Setpoint resistor RBOT: 9840 -> 360 V, 9320 -> 380 V, 10420 -> 340 V."""
import math

KS = 18 / 1188


def vea0(vrms, vo, rl, eff=0.93):
    ipk = math.sqrt(2) * vo**2 / rl / eff / vrms
    return min(9.9, 10 * ipk / (vrms * math.sqrt(2) * KS))


def ss(vrms, vo, rl, rbot, **kw):
    d = dict(VRMS=vrms, RL=rl, RBOT=rbot, VO0=vo, VEA0=vea0(vrms, vo, rl), VSPK0=4.71,  # peak-detector start value: 220 V level for all (180 V value made the .op fail)
            
             OPAMP="level2", MAXSTEP=0, TSTOP=0.35)
    d.update(kw)
    if d.get("LOAD") or d.get("LINE") or d.get("OPEN_FB"):
        d.setdefault("SAVE", "slow" if d["TSTOP"] > 2 else "med")
    else:
        d.setdefault("TSAVE", d["TSTOP"] - 0.12)
    return d


R360, R380, R340 = 9840.0, 9320.0, 10420.0
P = lambda vo, w: vo**2 / w          # load resistance for a power

# input-filter candidate from filter_opt.py (2026-12-23): smaller X caps + 1 mH DM choke damped by 47 ohm in parallel
# (the first idea, 220 uH + 2.2u/4.7u R-C dampers, was dropped: its extra 6.9 uF wrecks light-load PF)
# the original filter (first design; used for d01 / d03)
FILT0 = dict(CX1=0.47e-6, CX2=0.47e-6, LDC=0.0, RPDC=0.0, CDB=0.0, RDB=2.2)
FILT = dict(FILT0, CX1=0.1e-6, CX2=0.1e-6, LDM=1e-3, RDMD=47)

# filter option b (chosen 2026-12-23): ~100 uH choke on the DC side (bridge+ -> CBUS), 100 ohm across it, R-C damper
# 0.47 uF + 22 ohm across CBUS, CX1 0.1 uF, CX2 removed; 1N5408 bypass from bridge+ so mains-return charging skips the choke
FILT2 = dict(CX1=0.1e-6, CX2=0.0, LDC=100e-6, RLDC=0.1, RPDC=100, CDB=0.47e-6, RDB=22)   # adopted first (2026-12-23), then replaced by FILT3
# smaller damper (adopted 2026-12-23, to recover light-load THD): 0.22 uF + 68 ohm (best-damped pair in filter_opt_dc.py)
FILT3 = dict(FILT2, CDB=0.22e-6, RDB=68.0)
WE = dict(FILT3, RLDC=0.035, LDCSAT=4.42)     # Wurth 7447070 (datasheet DCR max 35 mOhm, L(I) fit)   # = gen.py defaults (adopted 2026-12-23 after f09-f14)
# mains dropout to 0 V from 0.30 s, returning exactly at a mains peak (worst case), 265 V, 380 V set, 360 W, relay stays closed
def DROP(ms):
    t1 = {45: 0.345, 85: 0.385}[ms]
    return dict(LINE=[(0, 265), (0.3, 265), (0.30001, 0), (t1, 0), (t1 + 1e-5, 265), (5, 265)], TSTOP=0.6)

CASES = {
    # ---- steady state, 360 W corners ----
    "s01_180V_360V_360W": ss(180, 360, P(360, 360), R360),
    "s02_220V_360V_360W": ss(220, 360, P(360, 360), R360),
    "s03_245V_360V_360W": ss(245, 360, P(360, 360), R360),
    "s04_260V_380V_360W": ss(260, 380, P(380, 360), R380),
    "s05_220V_340V_360W": ss(220, 340, P(340, 360), R340),
    "s06_180V_380V_360W": ss(180, 380, P(380, 360), R380),
    # ---- light load ----
    "s07_220V_360V_100W": ss(220, 360, P(360, 100), R360),
    "s08_220V_360V_50W": ss(220, 360, P(360, 50), R360),
    "s09_265V_380V_100W": ss(265, 380, P(380, 100), R380),
    # ---- worst cases for the current loop / multiplier ----
    "s10_180V_380V_360W_L400u": ss(180, 380, P(380, 360), R380, L=400e-6),
    "s11_180V_360V_360W_Woff50m": ss(180, 360, P(360, 360), R360, WOFF=0.05),
    # ---- input-filter fix candidate (FILT above) ----
    "f01_220V_360V_360W_filt": ss(220, 360, P(360, 360), R360, **FILT),
    "f02_180V_380V_360W_filt": ss(180, 380, P(380, 360), R380, **FILT),
    "f03_265V_380V_100W_filt": ss(265, 380, P(380, 100), R380, **FILT),
    "f04_220V_360V_100W_filt": ss(220, 360, P(360, 100), R360, **FILT),
    "f05_220V_360V_360W_filt2": ss(220, 360, P(360, 360), R360, **FILT2),
    "f06_180V_380V_360W_filt2": ss(180, 380, P(380, 360), R380, **FILT2),
    "f07_265V_380V_100W_filt2": ss(265, 380, P(380, 100), R380, **FILT2),
    "f08_220V_360V_100W_filt2": ss(220, 360, P(360, 100), R360, **FILT2),
    "f09_265V_380V_100W_filt3": ss(265, 380, P(380, 100), R380, **FILT3),
    "f10_220V_360V_100W_filt3": ss(220, 360, P(360, 100), R360, **FILT3),
    "f11_180V_380V_360W_filt3": ss(180, 380, P(380, 360), R380, **FILT3),
    "f12_180V_380V_360W_L400u_filt3": ss(180, 380, P(380, 360), R380, L=400e-6, **FILT3),
    # weak mains (200 uH source inductance, worst filter impedance peak in filter_opt_dc.py): stability check, both dampers
    "f13_180V_380V_360W_LL200u_filt3": ss(180, 380, P(380, 360), R380, LLINE=200e-6, **FILT3),
    "f14_180V_380V_360W_LL200u_filt2": ss(180, 380, P(380, 360), R380, LLINE=200e-6, **FILT2),
    # final design (2026-12-24): the real choke, Wurth 7447070 (100 uH, 6 A, 35 mOhm), with its inductance falling with current
    "g01_220V_360V_360W_we7447070": ss(220, 360, P(360, 360), R360, **WE),
    "g02_180V_380V_360W_we7447070": ss(180, 380, P(380, 360), R380, **WE),
    "g03_180V_380V_360W_LL200u_we7447070": ss(180, 380, P(380, 360), R380, LLINE=200e-6, **WE),
    "g04_220V_360V_100W_we7447070": ss(220, 360, P(360, 100), R360, **WE),
    "g05_265V_380V_100W_we7447070": ss(265, 380, P(380, 100), R380, **WE),
    # ---- mains dropout with the relay still closed: present filter (d01, d03) vs FILT2 (d02, d04) ----
    "d01_drop45ms_265V_filt0": ss(265, 380, P(380, 360), R380, **DROP(45), **FILT0),
    "d02_drop45ms_265V_filt2": ss(265, 380, P(380, 360), R380, **DROP(45), **FILT2),
    "d03_drop85ms_265V_filt0": ss(265, 380, P(380, 360), R380, **DROP(85), **FILT0),
    "d04_drop85ms_265V_filt2": ss(265, 380, P(380, 360), R380, **DROP(85), **FILT2),
    # ---- cross-check with the detailed TL072 macro-model (slow) ----
    "x01_220V_360V_360W_ADTL084": ss(220, 360, P(360, 360), R360, OPAMP="ADTL084", TSTOP=0.3),
    "x02_180V_380V_360W_L400u_ADTL084": ss(180, 380, P(380, 360), R380, L=400e-6, OPAMP="ADTL084", TSTOP=0.3),
    # ---- transients ----
    # load 100 W -> 360 W at 0.35 s, 360 W -> 100 W at 0.65 s, load fully removed at 0.95 s
    "t01_220V_loadsteps": ss(220, 360, P(360, 100), R360, TSTOP=1.3,
                             LOAD=[(0, P(360, 100)), (0.35, P(360, 360)), (0.65, P(360, 100)), (0.95, None)]),
    # 180 V: 20 W -> 360 W step at 0.2 s (worst dip); fast-timer start like the other ss() cases
    "t02_180V_step_to_360W": ss(180, 360, P(360, 20), R360, VEA0=0.5, TSTOP=0.7, LOAD=[(0, P(360, 20)), (0.2, P(360, 360))]),
    # output-sense divider top opens at 0.3 s (100 W): the 388 V stop must hold the output, no latch
    "t03_fault_fb_open": ss(220, 360, P(360, 100), R360, TSTOP=0.7, OPEN_FB=0.3),
    # same, with the 388 V stop disabled: the 394 V latch must trip and stay off
    "t04_fault_fb_open_nodyn": ss(220, 360, P(360, 100), R360, TSTOP=0.7, OPEN_FB=0.3, DISDYN=True),
    # brown-out: 220 V -> 150 V at 0.41 s -> 220 V at 0.81 s (200 W); then the GO delay and soft start must restart it
    "t05_brownout": ss(220, 360, P(360, 200), R360, TSTOP=1.5,
                       LINE=[(0, 220), (0.4, 220), (0.41, 150), (0.8, 150), (0.81, 220), (5, 220)]),
    # ---- full plug-in start-up (no initial conditions) ----
    "u01_plugin_220V_360W": dict(VRMS=220, RL=P(360, 360), RBOT=R360, STEADY=False, OPAMP="level2", MAXSTEP=0, TSTOP=4.5, SAVE="slow"),
    "u02_plugin_265V_100W": dict(VRMS=265, RL=P(380, 100), RBOT=R380, STEADY=False, OPAMP="level2", MAXSTEP=0, TSTOP=4.5, SAVE="slow"),
    # ---- low-voltage DC bring-up mode (JP1 + JP2), 72 V DC, 1 kOhm rheostat ----
    "b01_dc72_bringup": dict(DC=72, RL=1000, RBOT=R360, JP1=True, JP2=True, STEADY=False, OPAMP="level2",
                             MAXSTEP=0, TSTOP=4.5, SAVE="slow"),
}
