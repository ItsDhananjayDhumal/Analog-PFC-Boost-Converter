"""Write results/steady_state.csv and results/transients.csv from every finished case (LTspice .raw files).
Usage: python make_tables.py [parallel jobs, default 3]      All numbers are simulated, not measured.

Steady-state values use the last 0.1 s (five mains cycles), resampled every 2 us:
  pf                      real power / (rms voltage x rms current), 50 kHz ripple included; pf_below_2kHz leaves the ripple out
  thd_pct                 harmonics 2 to 40 relative to the 50 Hz component
  worst_harmonic          the harmonic closest to its IEC 61000-3-2 Class A limit (limits taken from a secondary source)
  duty_alternation_pct    change of the on-time from one switching period to the next (large = subharmonic oscillation)
  protection_active_pct   share of the time a protection circuit held the converter off
  pin_W, pout_W           not for efficiency: the MOSFET and diode models are approximate
Transients: vo_min_after_50ms_V includes the start-up, so it is not the dip after a load step (report, Table 8.3). All cases
except u01, u02 and b01 use shortened start-up timers, so their mains current peak at the start is not representative.
latch_arming_model: "transistor level" is the final circuit; "ideal switch" stands in for it, with the first version's timing.
gen.py always writes the final circuit, so re-running an "ideal switch" case changes its .cir file slightly."""
import csv
import pathlib
import sys
from concurrent.futures import ProcessPoolExecutor

import analyze
import cases
from rawread import read_raw

HERE = pathlib.Path(__file__).resolve().parent
SETPOINT = {9840.0: 360, 9320.0: 380, 10420.0: 340}                     # lower divider resistor -> output setpoint (V)


def filter_name(c):
    if c.get("LDCSAT"):
        return "final (saturating choke)"
    if c.get("LDM"):
        return "rejected: 1 mH AC choke"
    if c.get("LDC", 1) == 0:
        return "original: 2 x 0.47 uF X2"
    return "earlier damper 0.47 uF + 22 ohm" if c.get("CDB") == 0.47e-6 else "final (ideal choke)"


def one(name):
    analyze.PLOT = False
    c = cases.CASES[name]
    d = read_raw(HERE / f"{name}.raw")
    latch = "ideal switch" if "\nSlen " in (HERE / f"{name}.cir").read_text(encoding="latin-1") else "transistor level"
    head = dict(case=name, vin_rms_V=c.get("VRMS", "") if c.get("DC") is None else f"{c['DC']} DC",
                vo_set_V=151 if c.get("JP1") else SETPOINT[c["RBOT"]], filter=filter_name(c), latch_arming_model=latch)
    if name[0] in "sfgx":
        r = analyze.steady(name, d, c)
        k, frac = r["IEC"]
        return "s", head | dict(
            inductor_uH=round(c.get("L", 500e-6) * 1e6), pin_W=f"{r['Pin']:.1f}", pout_W=f"{r['Pout']:.1f}", pf=f"{r['PF']:.4f}",
            pf_below_2kHz=f"{r['PF_lf']:.4f}", thd_pct=f"{r['THD']:.2f}", i_mains_rms_A=f"{r['Irms']:.3f}",
            i_mains_above_2kHz_A=f"{r['Ihf']:.3f}", vo_mean_V=f"{r['Vo']:.1f}", vo_ripple_pp_V=f"{r['Vopp']:.2f}",
            i_inductor_peak_A=f"{r['ILpk']:.2f}", worst_harmonic=k, worst_harmonic_pct_of_class_A_limit=f"{100 * frac:.1f}",
            duty_alternation_pct=f"{r['alt']:.2f}", protection_active_pct=f"{r['fault']:.1f}")
    r = analyze.transient(name, d, c)
    f = lambda key, n=2: "" if r.get(key) is None else f"{r[key]:.{n}f}"
    return "t", head | dict(vo_max_V=f("Vo_max", 1), vo_min_after_50ms_V=f("Vo_min_after_50ms", 1), vo_end_V=f("Vo_end", 1),
                            latch_line_min_V=f("latch_min", 1), go_first_high_s=f("GO_first_high", 3), i_mains_peak_A=f("Iline_pk"),
                            i_inductor_peak_A=f("IL_pk"), surge_after_dropout_peak_A=f("Iline_pk_return"), surge_after_dropout_A2s=f("I2t_return"))


if __name__ == "__main__":
    names = [n for n in cases.CASES if (HERE / f"{n}.raw").exists()]
    if len(names) < len(cases.CASES):
        raise SystemExit("run these cases first (run.py): " + ", ".join(sorted(set(cases.CASES) - set(names))))
    with ProcessPoolExecutor(int(sys.argv[1]) if len(sys.argv) > 1 else 3) as ex:
        rows = list(ex.map(one, names))
    (HERE / "results").mkdir(exist_ok=True)
    for kind, file in (("s", "steady_state.csv"), ("t", "transients.csv")):
        table = [r for k, r in rows if k == kind]
        with open(HERE / "results" / file, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, table[0].keys())
            w.writeheader()
            w.writerows(table)
        print("wrote results/" + file, len(table), "cases")
