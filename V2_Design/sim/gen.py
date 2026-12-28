"""V2 PFC: generate the full switching LTspice netlist for one case.

Every component value is taken from ../design_calc.py (see chapters 4-6 of the design report). Models that are NOT datasheet-exact are
marked (approx) below. Usage:  from gen import netlist;  netlist(name, **params) -> writes <name>.cir
"""
import pathlib

HERE = pathlib.Path(__file__).parent

DEFAULTS = dict(
    VRMS=220.0, F=50.0, LINE=None,          # LINE: list of (t, Vrms) breakpoints for line steps / brown-out
    DC=None,                                # DC input voltage instead of mains (bring-up mode)
    RL=360.0, LOAD=None,                    # LOAD: list of (t, R or None) from t = 0; None = load removed
    RBOT=9840.0,                            # 9.1k + 220 + trimmer: 9840 -> 360 V, 9320 -> 380 V, 10420 -> 340 V
    JP1=False, JP2=False,
    L=500e-6, RL_DCR=0.1,
    CX1=0.1e-6, CX2=0.0,                    # adopted 2026-12-23 (filter option b); was 0.47 uF / 0.47 uF
    LLINE=20e-6, LLK=10e-6, CBUS=1e-6,     # mains inductance (approx), CM-choke leakage (approx, not in datasheet), bus film cap
    LDM=0.0, RDMD=0.0,                      # optional extra differential-mode choke (H) and its parallel damping resistor (ohm, 0 = none)
    CDX=0.0, RDX=2.2, CDB=0.22e-6, RDB=68.0, # R-C damping branches across CX1 and across CBUS (0 F = none); CBUS damper 0.47u+22R adopted, then 0.22u+68R (2026-12-23, better light-load THD)
    LDC=100e-6, RLDC=0.1, RPDC=100.0,       # adopted 2026-12-23: DC-side choke bridge+ -> CBUS node (H), its DCR (ASSUMED), parallel R (0 = none);
    LDCSAT=0.0,                             # >0 = choke inductance falls with current, L(I) = LDC / (1 + (I/LDCSAT)^2)
                                            # (fit to the Wurth 7447070 datasheet curve: 100/80/66/55/47/41 uH at 0/2/3/4/5/6 A -> LDCSAT 4.42 A)
                                            # the 1N5408 bypass diode then starts at bridge+, so the charging path skips the choke
    WOFF=0.0,                               # AD633 output offset (V); datasheet max +-50 mV
    TDEL=500e-9,                            # TL494 comparator 400 ns + TLP250H (max 500 ns) lumped (approx)
    STEADY=True,                            # True: rails on at t=0 and FAST timers (GO ~11 ms, soft start tau 47 ms,
                                            # latch arming ~13 ms) so the run reaches steady state quickly; False: real values
    TAUX=0.03,                              # (start-up runs) time the 12 V / +-15 V rails take to appear
    VO0=360.0, VEA0=5.3, VSPK0=4.71,        # initial conditions for STEADY runs
    DISDYN=False,                           # fault case: dynamic OVP comparator disabled
    OPEN_FB=None,                           # fault case: time at which the output-sense divider top opens
    TSTOP=0.3, TSAVE=0.0, MAXSTEP=100e-9,
    SAVE="full",
    UIC=False, OPTS="",
    OPAMP="ADTL084",                        # or "level2" (UniversalOpAmp2 with TL072 datasheet GBW/slew)
)


def netlist(name, **kw):
    p = dict(DEFAULTS, **kw)
    vpk = 2 ** 0.5 * p["VRMS"]
    OA = "ADTL084" if p["OPAMP"] == "ADTL084" else "level2 Avol=200k GBW=3Meg Slew=13Meg Ilimit=25m Rail=1.5 Vos=0 En=0 Enk=0 In=0 Ink=0 Rin=1T"
    L = []
    a = L.append
    a(f"* V2 PFC full switching model: {name}")
    # ---------------- mains or DC source ----------------
    if p["DC"] is not None:
        a(f"Vs ls nn PWL(0 0 1m {p['DC']})")
    else:
        if p["LINE"]:
            tab = ",".join(f"{t},{v*2**0.5:.4f}" for t, v in p["LINE"])
            a(f"Bs ls nn V=table(time,{tab})*sin(2*pi*{p['F']}*time)")
        else:
            a(f"Vs ls nn SINE(0 {vpk} {p['F']})")
    a("Rln1 ls 0 10Meg\nRln2 nn 0 10Meg")
    a(f"Rline ls l0 0.3\nLline l0 l1 {p['LLINE']}")              # mains source impedance (approx)
    a(f"CX1 l1 nn {p['CX1']}\nRB1 l1 nn 660k")
    if p["CDX"]:
        a(f"Cdx l1 dx {p['CDX']}\nRdx dx nn {p['RDX']}")
    if p["LDM"]:
        a(f"Llk l1 ldm {p['LLK']}\nLdm ldm l2 {p['LDM']} Rser=0.18")   # leakage + extra DM choke (0.18 ohm: Multicomp 1 mH 5.4 A part)
        if p["RDMD"]:
            a(f"Rdmd ldm l2 {p['RDMD']}")
    else:
        a(f"Llk l1 l2 {p['LLK']}")                     # CM-choke leakage seen by differential current (approx)
    if p["CX2"]:
        a(f"CX2 l2 nn {p['CX2']}")
    # NTC with relay bypass: relay closes ~10 ms after GO goes high
    a("Rntc l2 l3 10")
    a("Brl rl 0 V=if(V(go)>2,1,0)\nRrl rl rld 10k\nCrl rld 0 1u")
    a("Srel l2 l3 rld 0 SREL\n.model SREL SW(Ron=20m Roff=1G Vt=0.63 Vh=0.05)")
    # bridge (MB3510, approx model) and bus film cap (to the bridge side of the shunt)
    brp = "brp" if p["LDC"] else "bus"                   # bridge + node
    a(f"Db1 l3 {brp} DBR\nDb2 nn {brp} DBR\nDb3 bneg l3 DBR\nDb4 bneg nn DBR")
    if p["LDC"]:
        if p.get("LDCSAT"):                                # saturating choke: flux = LDC*Isat*atan(I/Isat)
            a(f"Ldc brp ldcm Flux={p['LDC']*p['LDCSAT']:.6g}*atan(x/{p['LDCSAT']})\nRldc ldcm bus {p['RLDC']}")
        else:
            a(f"Ldc brp bus {p['LDC']} Rser={p['RLDC']}")
        if p["RPDC"]:
            a(f"Rpdc brp bus {p['RPDC']}")
    a(".model DBR D(Is=10n N=1.8 Rs=10m Cjo=100p BV=1000)")
    a(f"CBUS bus bneg {p['CBUS']}")
    if p["CDB"]:
        a(f"Cdb bus db {p['CDB']}\nRdb db bneg {p['RDB']}")
    a("RSH 0 bneg 0.1")                                  # I(RSH) = inductor (bridge return) current, A
    # ---------------- power stage ----------------
    a(f"L2 bus sw {p['L']} Rser={p['RL_DCR']}")
    a("M1 sw gate 0 0 IRF840X")
    a(".model IRF840X VDMOS(Vto=3.5 Kp=3 Rd=1.5 Rs=50m Rg=1 Cgdmax=1.2n Cgdmin=15p a=0.3 Cgs=1.1n "
      "Cjo=500p m=0.5 Is=1n Rb=20m BV=500 tt=300n)")    # IRF840 (approx; Rd set for a hot junction)
    a("D3 sw vo DMUR\n.model DMUR D(Is=200n Rs=20m N=2 Cjo=150p Vj=1.3 M=0.5 tt=50n BV=600 Iave=16)")  # MUR1660CT (approx)
    a(f"D2 {brp} vo D5408\n.model D5408 D(Is=10n N=1.7 Rs=20m tt=2u BV=1000)")
    a("C1 vo cmid 1000u Rser=80m\nC2 cmid 0 1000u Rser=80m")   # ESR assumed
    a("RBAL1 vo cmid 100k\nRBAL2 cmid 0 100k\nCHF vo 0 0.1u")
    # load: conductance vs time; LOAD = [(t, R or None), ...] (None = load removed); default constant RL
    seg = p["LOAD"] or [(0, p["RL"])]
    pts = []
    for k, (t, r) in enumerate(seg):
        g = 0 if r is None else 1 / r
        if k == 0:
            pts.append((0, g))
        else:
            pts += [(t, pts[-1][1]), (t + 1e-6, g)]
    pts.append((100, pts[-1][1]))
    a("Bload vo 0 I=V(vo)*table(time," + ",".join(f"{t:g},{g:.6g}" for t, g in pts) + ")")
    # ---------------- auxiliary rails ----------------
    if p["STEADY"]:
        a("V12 p12 0 12\nVp15 p15 0 15\nVn15 n15 0 -15")
    else:
        t0 = p["TAUX"]
        a(f"V12 p12 0 PWL(0 0 {t0} 0 {t0+0.02} 12)")
        a(f"Vp15 p15 0 PWL(0 0 {t0} 0 {t0+0.02} 15)\nVn15 n15 0 PWL(0 0 {t0} 0 {t0+0.02} -15)")
    a("Bp5 p5 0 V=min(5,max(0,V(p12)-2))")               # TL494 5 V reference (needs VCC > ~7 V)
    a("Bref1 ref1 0 V=min(2.495,0.2*V(p15))\nBref2 ref2 0 V=min(2.495,0.2*V(p15))")   # two TL431B
    # ---------------- sensing ----------------
    if p["OPEN_FB"] is not None:
        a(f"Rt1 vo vs1 R=if(time>{p['OPEN_FB']},1e12,470k)")
    else:
        a("Rt1 vo vs1 470k")
    a(f"Rt2 vs1 vs2 470k\nRt3 vs2 vfb 470k\nRbot vfb 0 {p['RBOT']}")
    if p["JP1"]:
        a("Rjp1 vo vfb 998k")
    a("Ro1 vo o1 470k\nRo2 o1 o2 470k\nRo3 o2 ovpa 470k\nRx ovpa ovpb 196\nRy ovpb 0 8988")
    # mains shape + brown-out sense taken BEFORE the NTC (2 x 1N4007 from L and N; return via the main bridge's
    # lower diodes). Fix 2026-12-22: sensing the bus behind the NTC dead-locked start-up at 180 V with full load.
    a("Dsl l2 lsen D4007\nDsn nn lsen D4007\n.model D4007 D(Is=10n N=1.8 Rs=50m tt=3u Cjo=15p BV=1000)")
    a("Rs1 lsen s1 390k\nRs2 s1 s2 390k\nRs3 s2 vsin 390k\nRsb vsin 0 18k\nCsb vsin 0 2.2n")
    # ---------------- voltage loop ----------------
    a(f"XU1A ss vfb p15 n15 vea {OA}")
    a("Rz vfb za 220k\nCz za vea 330n\nCp vfb vea 27n")
    a("DZ68 zm vea DZ68\nDZ24 zm vfb DZ24")
    a(".model DZ68 D(BV=6.8 Ibv=1m Rs=5 Is=1n)\n.model DZ24 D(BV=2.4 Ibv=1m Rs=10 Is=1n)")
    a(f"Rss ref1 ss 100k\nCss ss 0 {'0.47u' if p['STEADY'] else '3.3u'}\nDss ss ssr D1N4148\nRssr ssr go 1k")
    # ---------------- multiplier (AD633, behavioural) and current loop ----------------
    a(f"Bw w 0 V=limit(V(vea)*V(vsin)/10+{p['WOFF']},-11,11)")
    a(f"XU1B 0 can p15 n15 ca {OA}")
    a("Rmo w can 22k\nRci bneg can 2.2k\nRf can cf 3.3k\nCfz cf ca 8.2n\nCfp can ca 1.8n")
    a("Rdtc ca dtc 4.7k\nDdtc 0 dtc DBAT\nDz47 0 dtc DZ47")
    a(".model DBAT D(Is=1u N=1.1 Rs=1 Cjo=10p)\n.model DZ47 D(BV=4.7 Ibv=1m Rs=10 Is=1n)")
    a(".model D1N4148 D(Is=2.52n Rs=.568 N=1.752 Cjo=4p M=.4 tt=20n)")
    # fault PNP: pulls DTC to ~4 V when FAULT_N is low
    a("Rfp p5 fault_n 10k\nCfn fault_n 0 2.2n")
    a("QF qc qb p5 0 PNPGEN\nRqb qb fault_n 10k\nRqc qc qd 220\nDq qd dtc D1N4148")
    a(".model PNPGEN PNP(Is=10f Bf=200 Vaf=50 Cjc=5p Cje=10p Tf=0.5n)")
    # ---------------- TL494 (behavioural) + TLP250H ----------------
    a("Vsaw saw 0 PULSE(0 3 0 19.95u 50n 0 20u)")
    a("Bpwm pwx 0 V=if(V(saw)>V(dtc)+0.11,1,0)\nRpws pwx pwm 50")
    a(f"Tdel pwm 0 pwmd 0 Td={p['TDEL']} Z0=50\nRpwt pwmd 0 50")
    a("Rle p12 led_en 10k")
    a("Bdrv gd 0 V=if(V(pwmd)>0.25,1,0)*if(V(led_en)>1.0,1,0)*if(V(p12)>9.5,V(p12),0)")
    a("Rg gd gate 12\nRgs gate 0 10k")
    # ---------------- comparators (LM393, behavioural, open collector, ~0.7 us) ----------------
    def comp(nm, cond_low, out):
        a(f"Bc{nm} c{nm} 0 V=if({cond_low},1,0)\nRc{nm} c{nm} c{nm}d 1k\nCc{nm} c{nm}d 0 0.7n")
        a(f"Sc{nm} {out} 0 c{nm}d 0 SCMP")
    a(".model SCMP SW(Ron=50 Roff=100Meg Vt=0.5 Vh=0)")
    # dynamic OVP: output = FAULT_N; hysteresis REF2 -4.7k- (+) -750k- FAULT_N
    a("Rdh1 ref2 dyp 4.7k\nRdh2 fault_n dyp 750k")
    comp("dyn", "0" if p["DISDYN"] else "V(ovpa)>V(dyp)", "fault_n")
    # latched OVP
    a("Rlp ref2 latp 10k\nRlpu p12 latch 10k")
    comp("lat", "V(ovpb)>V(latp)", "latch")
    a("Dlat latp latm D1N4148")
    # latch enable, transistor level (verified in sim/bench/latch_fix_bench.cir)
    a("QL latm qlb latch BC547B\nRql zl qlb 10k\nRql2 qlb latch 100k\nDzl zl lz BZX84C8V2L\nDlen len lz D1N4148")
    a(".model BC547B NPN(IS=2.39E-14 NF=1.008 ISE=3.545E-15 NE=1.541 BF=294.3 IKF=0.1357 VAF=63.2 NR=1.004 ISC=6.272E-14 NC=1.243 BR=7.946 IKR=0.1144 VAR=25.9 RB=1 IRB=1.00E-06 RBM=1 RE=0.4683 RC=0.85 XTB=0 EG=1.11 XTI=3 CJE=1.358E-11 VJE=0.65 MJE=0.3279 TF=4.391E-10 XTF=120 VTF=2.643 ITF=0.7495 PTF=0 CJC=3.728E-12 VJC=0.3997 MJC=0.2955 XCJC=0.6193 TR=1.00E-32 CJS=0 VJS=0.75 MJS=0.333 FC=0.9579)")
    a(".model BZX84C8V2L D(Is=.8n Rs=.5 Cjo=135p nbv=3 bv=8.2 Ibv=1m)")
    a(f"Rlen p12 len 100k\nClen len 0 {'10n' if p['STEADY'] else '10u'}")
    a("Dlf fault_n latch D1N4148\nDll led_en latch D1N4148")
    # cycle-by-cycle OCP
    a("Rocp1 bneg nocp 2.4k\nRocp2 ref2 nocp 10k\nCocp nocp 0 100p\nDocp 0 nocp DBAT")
    comp("ocp", "V(nocp)<0", "fault_n")
    # brown-out: precision peak detector, divider, hysteresis
    a(f"XU3A vsin hold p15 n15 pk {OA}\nDpk pk hold D1N4148\nChold hold 0 1u")
    a("Rbo1 hold bop 91k\nRbo2 bop 0 270k\nRboh bo bop 2.2Meg\nRbopu p5 bo 10k")
    if p["JP2"]:
        a("Rjp2 p5 bop 1k")
    comp("bo", "V(bop)<V(ref2)", "bo")
    a("Dbt tmr bo D1N4148")
    # 12 V under-voltage
    a("Ruv1 p12 uvp 33k\nRuv2 uvp 0 10k\nRuvpu p12 uv 10k")
    comp("uv", "V(uvp)<V(ref2)", "uv")
    a("Dut tmr uv D1N4148\nDul led_en uv D1N4148")
    # GO timer
    a(f"Rtm p12 tmr 1Meg\nCtm tmr 0 {'47n' if p['STEADY'] else '4.7u'}\nRgo p12 go 10k")
    comp("go", "V(tmr)<V(ref2)", "go")
    a("Dlg led_en go D1N4148")
    # ---------------- analysis ----------------
    a(".lib ADTL084.lib" if p["OPAMP"] == "ADTL084" else ".lib UniversalOpAmp2.lib")
    if p.get("USE_IC"):
        vo0 = p["VO0"]
        a(f".ic V(vo)={vo0} V(cmid)={vo0/2} V(tmr)=11 V(len)=11.5 V(ss)=2.495 V(rld)=1 V(go)=12 "
          f"V(vea)={p['VEA0']} V(za)=2.495 V(vfb)=2.495 V(hold)={p['VSPK0']} V(fault_n)=5 V(latch)=12 V(bo)=5 V(uv)=12 "
          f"V(led_en)=12")
    SAVES = dict(
        full="V(vo) I(L2) I(RSH) V(ls) V(nn) I(Rline) V(vea) V(w) V(ca) V(dtc) V(gate) V(fault_n) V(latch) V(go) "
             "V(ss) V(tmr) V(bo) V(hold) V(vsin) V(led_en) V(bus) I(D2) I(Rntc) I(Srel) V(len) I(Bload) V(uv)",
        med="V(vo) I(L2) V(ls) V(nn) I(Rline) V(vea) V(fault_n) V(latch) V(go) V(ss) V(led_en) I(Bload) V(bo)",
        slow="V(vo) V(ls) V(nn) I(Rline) V(vea) V(latch) V(go) V(ss) V(led_en) V(tmr) V(len) V(hold) V(bo) V(uv) "
             "I(Rntc) I(Srel) I(D2) I(Bload)")
    extra = (" I(Ldc)" if p["LDC"] else "") + (" I(Rpdc)" if p["LDC"] and p["RPDC"] else "") + (" I(Rdb)" if p["CDB"] else "") \
        + (" V(bus)" if p["SAVE"] != "full" else "")
    a(".save " + SAVES[p["SAVE"]] + extra)
    if p["SAVE"] != "full":
        a(".options plotreltol=0.01 plotvntol=10m plotabstol=1m")
    a(".options numdgt=7")
    if p["OPTS"]:
        a(".options " + p["OPTS"])
    a(f".tran 0 {p['TSTOP']} {p['TSAVE']} {p['MAXSTEP']}" + (" uic" if p["UIC"] else ""))
    a(".end")
    path = HERE / f"{name}.cir"
    path.write_text("\n".join(L) + "\n", encoding="latin-1")
    return path
