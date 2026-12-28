"""
Cross-check: the board netlist (netlist.py) against the LTspice netlist that passed all simulations.

  - Every resistor, capacitor, inductor and diode in the simulation must exist on the boards between the same nets,
    with the same value (resistors 1 %, capacitors 2 %). Real-only middle nodes of series chains (two 330k for one
    660k, two 5 ohm NTCs for one 10 ohm, 8.87k + 118 for 8988, 9.1k + 220 + trimmer for RBOT) are folded first.
  - Every op-amp, comparator, multiplier, reference, transistor and switch of the simulation is checked pin by pin
    against the real IC / transistor it stands for.
  - Every board part that has no simulation counterpart must be on the EXPECTED_EXTRA list, with the reason.
Run: python check_vs_sim.py      (exit code 0 = PASS)
"""
import re, sys, pathlib
from netlist import PARTS, PART

SIM = pathlib.Path(__file__).parent.parent / "sim"
NORM = {"GND": "0", "lf": "l1", "nin": "nn"}          # real net -> simulation node (before the CM choke)
nm = lambda n: NORM.get(n, n)


def val(s):
    s = s.strip().lower().replace("meg", "e6")
    m = re.match(r"^([0-9.]+(?:e[-+]?[0-9]+)?)\s*([a-z]*)", s)
    x = float(m.group(1)); suf = m.group(2)
    mult = {"f": 1e-15, "p": 1e-12, "n": 1e-9, "u": 1e-6, "m": 1e-3, "k": 1e3, "r": 1, "": 1}
    return x * mult.get(suf[:1], 1) if suf not in ("meg",) else x * 1e6


def real_value(v):
    t = v.split()[0].replace("R", "").replace("ohm", "")
    if t.endswith("M"):                                   # board values use M = mega (SPICE would read milli)
        return float(t[:-1]) * 1e6
    return val(t)


def sim_elements(cir):
    out = []
    for line in pathlib.Path(cir).read_text(encoding="latin-1").splitlines():
        if not line or line[0] in "*.":
            continue
        f = line.split()
        out.append(f)
    return out


DMODEL = {"D1N4148": "1N4148", "DBAT": "BAT85", "DZ68": "6.8V", "DZ24": "2.4V", "DZ47": "4.7V", "D4007": "1N4007",
          "D5408": "1N5408", "DMUR": "MUR1660CT", "BZX84C8V2L": "8.2V"}
IGNORE = re.compile(r"^(Rln[12]|Rline|Lline|Vs|Bs|Bload|V12|Vp15|Vn15|Bp5|Bref[12]|Bw|Vsaw|Bpwm|Rpws|Tdel|Rpwt|Bdrv|Brl|Rrl|Crl|"
                    r"Srel|[BRCS]c(dyn|lat|ocp|bo|uv|go)\w*|XU\w+|QF|M1|D3|Db[1-4]|L2|Llk|Rg$|C[12]$)")


def main(cir, jumpers=False):
    errs, notes = [], []
    el = sim_elements(cir)
    simnodes = {n for f in el for n in f[1:3]}
    # ---------- real 2-terminal parts, with series folding of real-only middle nodes ----------
    two = []                                              # (refs, kind, a, b, value or (lo, hi))
    for ref, kind, v, pins, note, b in PARTS:
        if kind in ("R", "R2W", "R3W", "NTC"):
            two.append(([ref], "R", nm(pins[1]), nm(pins[2]), real_value(v)))
        elif kind == "TRIM":
            two.append(([ref], "R", nm(pins[1]), nm(pins[3]), (0.0, 1000.0)))
        elif kind in ("CC", "CF", "CFB", "CFS", "CF630", "CX", "CY", "CE", "CBIG"):
            a, b_ = (pins[1], pins[2]) if 1 in pins else (pins["+"], pins["-"])
            two.append(([ref], "C", nm(a), nm(b_), val(v.split()[0].replace("F", ""))))
        elif kind == "JMP" and jumpers:
            two.append(([ref], "R", nm(pins[1]), nm(pins[2]), 0.0))
    changed = True
    while changed:
        changed = False
        count = {}
        for p in two:
            for n in p[2:4]:
                count[n] = count.get(n, 0) + 1
        for mid, c in count.items():
            if c != 2 or mid in simnodes or mid == "0":
                continue
            pr = [p for p in two if mid in p[2:4] and p[1] == "R"]
            if len(pr) != 2:
                continue
            ends = [p[3] if p[2] == mid else p[2] for p in pr]
            lo = sum(p[4][0] if isinstance(p[4], tuple) else p[4] for p in pr)
            hi = sum(p[4][1] if isinstance(p[4], tuple) else p[4] for p in pr)
            for p in pr:
                two.remove(p)
            two.append((pr[0][0] + pr[1][0], "R", ends[0], ends[1], (lo, hi) if lo != hi else lo))
            changed = True
            break
    diodes = [([ref], pins["A"], pins["K"], v) for ref, kind, v, pins, note, b in PARTS if kind in ("D", "DZ")]
    used = set()
    # ---------- passives and diodes ----------
    for f in el:
        name = f[0]
        if IGNORE.match(name):
            continue
        k = name[0].upper()
        if k in "RC":
            a, b_, sv = f[1], f[2], f[3]
            if sv.startswith("R="):                       # open-feedback fault model
                sv = "470k"
            x = val(sv)
            tol = 0.01 if k == "R" else 0.02
            hit = None
            for p in two:
                if p[1] != k or {p[2], p[3]} != {a, b_}:
                    continue
                pv = p[4]
                ok = (pv[0] * 0.999 <= x <= pv[1] * 1.001) if isinstance(pv, tuple) else abs(pv - x) <= tol * max(x, 1e-15)
                if ok and tuple(p[0]) not in used:
                    hit = p; break
            if hit:
                used.add(tuple(hit[0])); notes.append(f"{name:7s} {a}-{b_} {sv:>8s}  ==  {'+'.join(hit[0])}")
            else:
                errs.append(f"{name} ({a}-{b_}, {sv}) has no matching part on the boards")
        elif k == "L" and name == "Ldc":
            p = PART["LDC"][3]
            ok = {p[1], p[2]} == {f[1], f[2]}
            (notes if ok else errs).append(f"Ldc {f[1]}-{f[2]} {'==' if ok else '!= board'} LDC")
            used.add(("LDC",))
        elif k == "D":
            a, kk, model = f[1], f[2], f[3]
            want = DMODEL.get(model)
            hit = [d for d in diodes if nm(d[1]) == a and nm(d[2]) == kk and want and want in d[3] and tuple(d[0]) not in used]
            if hit:
                used.add(tuple(hit[0][0])); notes.append(f"{name:7s} {a}->{kk} {model:8s} ==  {hit[0][0][0]}")
            else:
                errs.append(f"diode {name} ({a}->{kk}, {model}) has no matching part")
    # ---------- active parts, pin by pin ----------
    def pin(ref, p):
        return nm(PART[ref][3].get(p, "NC"))
    def need(cond, msg):
        (notes if cond else errs).append(("OK   " if cond else "FAIL ") + msg)
    sim = {f[0]: f for f in el}
    for xu, (ref, ip, im, vp, vn, o) in {"XU1A": ("U1", 3, 2, 8, 4, 1), "XU1B": ("U1", 5, 6, 8, 4, 7),
                                         "XU3A": ("U9", 3, 2, 8, 4, 1)}.items():
        f = sim[xu]
        need([pin(ref, ip), pin(ref, im), pin(ref, vp), pin(ref, vn), pin(ref, o)] == f[1:6],
             f"{xu} {f[1:6]} == {ref} pins {ip},{im},{vp},{vn},{o}")
    need(sim["Bw"][1] == pin("U2", 7) and "V(vea)*V(vsin)" in sim["Bw"][3] and pin("U2", 1) == "vea" and pin("U2", 3) == "vsin"
         and all(pin("U2", q) == "0" for q in (2, 4, 6)), "AD633: W = X1*Y1/10, X1 = vea, Y1 = vsin, X2 = Y2 = Z = GND")
    # comparators: output low when V(a) > V(b)  ->  IN- = a, IN+ = b
    halves = [(r, 2, 3, 1) for r in ("U4", "U5", "U6")] + [(r, 6, 5, 7) for r in ("U4", "U5", "U6")]
    for name, f in sim.items():
        if not re.match(r"^Bc\w+$", name):
            continue
        m = re.search(r"if\((.+?)([<>])(.+?),1,0\)", " ".join(f[3:]))
        a, op, b_ = m.group(1), m.group(2), m.group(3)
        node = lambda s: "0" if s.strip() == "0" else re.match(r"V\((\w+)\)", s.strip()).group(1)
        if a.strip() == "0" and b_.strip() == "0":
            continue                                       # comparator disabled in this case
        inm, inp = (node(a), node(b_)) if op == ">" else (node(b_), node(a))
        out = sim["S" + name[1:]][1]
        hit = [h for h in halves if (pin(h[0], h[1]), pin(h[0], h[2]), pin(h[0], h[3])) == (inm, inp, out)]
        need(bool(hit), f"comparator {name[2:]}: IN- {inm}, IN+ {inp}, out {out} == "
             + (f"{hit[0][0]} pins {hit[0][1]},{hit[0][2]},{hit[0][3]}" if hit else "nothing"))
    for r in ("U4", "U5", "U6"):
        need(pin(r, 8) == "p12" and pin(r, 4) == "0", f"{r} supply 12 V / GND")
    for r in ("U1", "U9", "U2"):
        need(pin(r, 8) == "p15" and pin(r, {"U2": 5}.get(r, 4)) == "n15", f"{r} supply +-15 V")
    need(pin("U7", "K") == pin("U7", "R") == "ref1" and pin("U7", "A") == "0", "TL431 U7 = REF1")
    need(pin("U8", "K") == pin("U8", "R") == "ref2" and pin("U8", "A") == "0", "TL431 U8 = REF2 (separate chip)")
    need(pin("U3", 14) == "p5" and pin("U3", 4) == "dtc" and pin("U3", 12) == "p12" and pin("U3", 13) == "0"
         and pin("U3", 1) == pin("U3", 16) == "0" and pin("U3", 2) == pin("U3", 15) == "p5",
         "TL494: REF = p5, DTC = dtc, VCC 12 V, parallel outputs, own error amps disabled")
    need(PART["RT"][3] == {1: "rt", 2: "GND"} and pin("U3", 6) == "rt" and pin("U3", 5) == "ct", "TL494 RT/CT on pins 6/5")
    f = sim["QF"]
    need((pin("QF", "C"), pin("QF", "B"), pin("QF", "E")) == tuple(f[1:4]) and "PNP" in "".join(f), "QF PNP C/B/E")
    need((pin("Q1", "D"), pin("Q1", "G"), pin("Q1", "S")) == tuple(sim["M1"][1:4]), "M1 = Q1 IRF840 D/G/S")
    need(pin("D3", "A1") == pin("D3", "A2") == sim["D3"][1] and pin("D3", "K") == sim["D3"][2], "D3 = MUR1660CT")
    need({pin("K1", 3), pin("K1", 4)} == set(sim["Srel"][1:3]) and pin("QK1", "G") == "go", "relay contacts l2-l3, driven by GO")
    f = sim["QL"]
    need((pin("QL", "C"), pin("QL", "B"), pin("QL", "E")) == tuple(f[1:4]) and "BC547" in f[4] and PART["QL"][2] == "BC547",
         "QL BC547 C/B/E (latch enable, transistor level)")
    need(pin("JBA", 1) == "l3" and pin("JBA", 2) == "nn" and pin("JBD", 1) == "brp" and pin("JBD", 2) == "bneg",
         "bridge terminal JB: AC = l3 / nn, + = brp, - = bneg (simulated Db1-Db4)")
    need({pin("L2", 1), pin("L2", 2)} == set(sim["L2"][1:3]), "boost inductor L2 = L2 nodes")
    need({pin("L1", 1), pin("L1", 4)} == {"l1", "l2"}, "CM choke live winding = Llk position")
    need(pin("C1", "+") == "vo" and pin("C1", "-") == pin("C2", "+") == "cmid" and pin("C2", "-") == "0", "output caps")
    # gate-drive chain (simulated as one behavioural source Bdrv): TL494 E -> 1k -> TLP250H LED -> QE (LED_EN) -> GND
    need(pin("U3", 9) == pin("U3", 10) == pin("RLED", 1) == "eout" and pin("RLED", 2) == pin("U20", 2) == "leda"
         and pin("U20", 3) == pin("QE", "C") == "ledk" and PART["RQE1"][3][1] == "led_en" and pin("U20", 6) == pin("RG", 1)
         and pin("RG", 2) == "gate", "gate chain: TL494 E1/E2 -> RLED -> TLP250H -> RG -> gate, LED return switched by LED_EN")
    # ---------- board parts without a simulation counterpart ----------
    EXPECTED_EXTRA = {
        "JM", "F1", "RV1", "CY1", "CY2", "PS1", "CP1", "CP2", "CC1", "CC2", "CC3", "CC4", "CC5", "CC6", "CC7",
        "CU1", "CU2", "CU3", "CU4", "CU5", "CU6", "CU7", "CU8", "CU9", "CU10", "CU11", "CG1", "CG2", "DK1", "QK1", "RK1",
        "JBA", "JBD", "JO", "JMC", "JPC1", "JPC2", "JCM", "JCP1", "JCP2", "U20", "RG", "DZG", "RT", "CT", "RLED",
        "QE", "RQE1", "RQE2", "QL", "PM1", "U7", "U8", "U1", "U2", "U3", "U4", "U5", "U6", "U9",
        "K1", "L1", "L2", "Q1", "D3", "QF", "C1", "C2", "LDC", "RR1", "RR2"} | {f"TP{i}" for i in range(1, 12)}
    if not jumpers:
        EXPECTED_EXTRA |= {"RJ1", "RJ2", "JP1", "RJP2", "JP2"}
    usedrefs = {r for t in used for r in t}
    for ref, kind, v, pins, note, b in PARTS:
        if ref not in usedrefs and ref not in EXPECTED_EXTRA:
            errs.append(f"{ref} ({v}) is on the board but matches nothing in the simulation and is not an expected extra")
    return errs, notes


if __name__ == "__main__":
    ok = True
    for cir, jp in (("u01_plugin_220V_360W.cir", False), ("b01_dc72_bringup.cir", True)):
        errs, notes = main(SIM / cir, jp)
        print(f"===== {cir} (jumpers {'fitted' if jp else 'out'}): {len(notes)} matches, {len(errs)} problems")
        for e in errs:
            print("  PROBLEM:", e)
        ok &= not errs
        if "-v" in sys.argv:
            for n in notes:
                print("   ", n)
    print("BOARD vs SIMULATION:", "PASS" if ok else "FAIL")
    sys.exit(0 if ok else 1)
