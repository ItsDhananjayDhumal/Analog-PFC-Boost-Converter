"""
V2 PFC: THE single source of truth for every part and connection on the three 10 x 15 cm perfboards.
Used by check_vs_sim.py (compares it with the simulated LTspice netlist), the layout scripts and the schematic.

Net names follow the simulation (sim/gen.py) wherever the node exists there, so the comparison is direct:
    GND here = node 0 there (the control ground = power return = the ground end of the 0.1 ohm shunt).
Nets that only exist in the real circuit (mains entry, filter, TL494 hook-up, drivers, decoupling) have their own names.

Boards (three 10 x 15 cm pad-per-hole perfboards, the size of the previous prototype; one power board was too small):
         "M" = MAINS board (inlet, fuse, filter, aux supply, inrush NTC + relay, mains-shape sense)
         "P" = BOOST board (DC filter, shunt, MOSFET, diode, output caps, gate driver, sense dividers)
         "C" = CONTROL board (everything at <= 15 V)
         Off-board: the MB3510 bridge (wired) and the heatsink. The 500 uH inductor is on the boost board (2026-12-28).
EVERY net, including GND and the control board, is at MAINS POTENTIAL while plugged in (no isolation transformer).

Pinouts used (checked 2026-12-23 against the makers' datasheets):
  TL072 / LM393 DIP-8 (TI SLOS080W / SLCS005AH): 1 OUT1, 2 IN1-, 3 IN1+, 4 V- / GND, 5 IN2+, 6 IN2-, 7 OUT2, 8 V+
  AD633 PDIP-8 (ADI, Table 4): 1 X1, 2 X2, 3 Y1, 4 Y2, 5 -VS, 6 Z, 7 W, 8 +VS
  TL494 DIP-16 (TI SLVS074I): 1 1IN+, 2 1IN-, 3 FEEDBACK, 4 DTC, 5 CT, 6 RT, 7 GND, 8 C1, 9 E1, 10 E2, 11 C2,
                              12 VCC, 13 OUTPUT CTRL, 14 REF, 15 2IN-, 16 2IN+
  TLP250H DIP-8 (Toshiba): 1 NC, 2 anode, 3 cathode, 4 NC, 5 GND, 6 VO, 7 NC, 8 VCC   (pin 7 is NOT an output)
  MPE-12D15 SIP (multicomp): 1 Vin, 2 GND, 5 -Vo, 6 0V, 7 +Vo
  HLK-10M12 (EasyEDA C403746): 1 AC, 2 AC, 3 -Vo, 4 +Vo
  JQX-102F-P/012 (EasyEDA C95868): 1, 2 coil, 3 COM, 4 NO
  744824101 (Wurth datasheet): winding 1 = pins 1 -> 4, winding 2 = pins 2 -> 3 (dots at 1 and 2)
  BC547 / BC557 / BC337 TO-92: C B E;   2N7000 TO-92: S G D;   TL431: pins named K / R / A (makers differ!)
  IRF840 / MUR1660CT TO-220: named G D S / A K A (lead order checked with a meter at build time)
"""

# (ref, kind, value, {pin: net}, note, board)
PARTS = [
    # ================================ POWER BOARD: mains entry, filter, aux supply, inrush ================================
    ("JM", "TB3", "3-way 5.08 mm screw terminal", {1: "lin", 2: "nin", 3: "pe"}, "mains in: 1 = L (brown), 2 = N (blue), 3 = earth (green-yellow)", "M"),
    ("F1", "FUSE", "T4A 250 V 5x20 time-lag + PCB holder", {1: "lin", 2: "lf"}, "in the live wire, first part after the terminal", "M"),
    ("RV1", "MOV", "14D471K varistor", {1: "lf", 2: "nin"}, "surge absorber after the fuse", "M"),
    ("CX1", "CX", "0.1uF X2 275VAC", {1: "lf", 2: "nin"}, "differential-mode filter cap (was 0.47 uF, changed 2026-12-23)", "M"),
    ("RB1", "R", "330k 0.5W", {1: "lf", 2: "rbm"}, "X-cap discharge, 2 in series (each sees <= 188 V peak)", "M"),
    ("RB2", "R", "330k 0.5W", {1: "rbm", 2: "nin"}, "", "M"),
    ("L1", "CMC", "Wurth 744824101 1mH 10A", {1: "lf", 4: "l2", 2: "nin", 3: "nn"}, "common-mode choke: live 1 -> 4, neutral 2 -> 3", "M"),
    ("CY1", "CY", "2.2nF Y2", {1: "l2", 2: "pe"}, "live (after choke) to earth", "M"),
    ("CY2", "CY", "2.2nF Y2", {1: "nn", 2: "pe"}, "neutral (after choke) to earth", "M"),
    ("PS1", "HLK", "HLK-10M12", {1: "l2", 2: "nn", 3: "GND", 4: "p12"}, "12 V 10 W isolated aux supply, fed before the NTC", "M"),
    ("CP1", "CE", "470uF 25V", {"+": "p12", "-": "GND"}, "12 V bulk at the HLK output", "M"),
    ("CP2", "CC", "100nF", {1: "p12", 2: "GND"}, "", "M"),
    ("NTC1", "NTC", "5D-20 (5 ohm)", {1: "l2", 2: "ntcm"}, "inrush limiter, 2 x 5 ohm in series = 10 ohm (or one 10D-20 across both footprints' outer holes)", "M"),
    ("NTC2", "NTC", "5D-20 (5 ohm)", {1: "ntcm", 2: "l3"}, "", "M"),
    ("K1", "RELAY", "JQX-102F-P/012 (12V, 20A)", {1: "rlyk", 2: "p12", 3: "l2", 4: "l3"}, "shorts the NTCs ~10 ms after GO; COM = l2, NO = l3; coil has no polarity (pin 2 = +12 V here for the layout)", "M"),
    ("DK1", "D", "1N4007", {"A": "rlyk", "K": "p12"}, "relay-coil flyback diode", "M"),
    ("QK1", "TO92M", "2N7000", {"S": "GND", "G": "go", "D": "rlyk"}, "relay driver: GO high = relay on (coil 75 mA)", "M"),
    ("RK1", "R", "100k", {1: "go", 2: "GND"}, "keeps the relay off if the control wire is unplugged", "M"),
    # mains-shape / brown-out sense, taken before the NTC (2 x 1N4007; return through the bridge's lower diodes)
    ("JBA", "TB2", "2-way 5.08 mm screw terminal", {1: "l3", 2: "nn"}, "to the MB3510 bridge AC terminals (heavy wire)", "M"),
    ("JMC", "TB4", "4-way 5.08 mm screw terminal", {1: "p12", 2: "GND", 3: "go", 4: "vsin"}, "to control JCM", "M"),
    ("DSL", "D", "1N4007", {"A": "l2", "K": "lsen"}, "mains-shape sense from L", "M"),
    ("DSN", "D", "1N4007", {"A": "nn", "K": "lsen"}, "mains-shape sense from N", "M"),
    ("RS1", "R", "390k", {1: "lsen", 2: "s1"}, "mains-shape divider top (3 x 390k, each <= 125 V)", "M"),
    ("RS2", "R", "390k", {1: "s1", 2: "s2"}, "", "M"),
    ("RS3", "R", "390k", {1: "s2", 2: "vsin"}, "low end = vsin (<= 6 V), goes to the control board", "M"),
    # ================================ POWER BOARD: bridge side, DC filter, shunt ================================
    ("JBD", "TB2", "2-way 5.08 mm screw terminal", {1: "brp", 2: "bneg"}, "from the MB3510 bridge on the heatsink: 1 = +, 2 = -", "P"),
    ("LDC", "LCHOKE", "Wurth 7447070 100uH 6A", {1: "brp", 2: "bus"}, "DC-side filter choke (adopted 2026-12-23); Wurth 7447070 chosen 2026-12-24 (simulated in cases g01-g05)", "P"),
    ("RPDC", "R", "100R 1W", {1: "brp", 2: "bus"}, "damps LDC (0.085 W)", "P"),
    ("CBUS", "CFB", "1uF 450VDC film", {1: "bus", 2: "bneg"}, "supplies the inductor's 50 kHz ripple; - to the bridge side of the shunt", "P"),
    ("CDB", "CFS", "0.22uF 450VDC film", {1: "bus", 2: "db"}, "CBUS damper (0.22 uF + 68 ohm, adopted 2026-12-23)", "P"),
    ("RDB", "R", "68R 1W", {1: "db", 2: "bneg"}, "0.23 W worst", "P"),
    ("D2", "D", "1N5408", {"A": "brp", "K": "vo"}, "bypass: charges the output caps at plug-in without the inductor (200 A IFSM part)", "P"),
    ("RSH", "R3W", "0.1R 3W", {1: "GND", 2: "bneg"}, "current shunt; pin 1 = STAR POINT (all grounds meet here)", "P"),
    # ================================ POWER BOARD: boost stage, output ================================
    ("L2", "LBOOST", "500uH Prototype-2 inductor (yours)", {1: "bus", 2: "sw"},
     "boost inductor, soldered on the board like on the old one (2026-12-28); each pin row lands on its own trail", "P"),
    ("Q1", "TO220", "IRF840", {"G": "gate", "D": "sw", "S": "GND"}, "on the heatsink (insulated), leads into the board edge", "P"),
    ("D3", "TO220D", "MUR1660CT", {"A1": "sw", "K": "vo", "A2": "sw"}, "both legs in parallel; on the heatsink (insulated)", "P"),
    ("CHF", "CF630", "0.1uF 630V film", {1: "vo", 2: "GND"}, "right next to D3 K and Q1 S: short loop for the switching current", "P"),
    ("C1", "CBIG", "1000uF 450V CD296", {"+": "vo", "-": "cmid"}, "output cap, upper", "P"),
    ("C2", "CBIG", "1000uF 450V CD296", {"+": "cmid", "-": "GND"}, "output cap, lower", "P"),
    ("RBAL1", "R2W", "100k 2W", {1: "vo", 2: "cmid"}, "balances the two caps and discharges them (~200 s)", "P"),
    ("RBAL2", "R2W", "100k 2W", {1: "cmid", 2: "GND"}, "", "P"),
    ("JO", "TB2", "2-way 5.08 mm screw terminal", {1: "vo", 2: "GND"}, "OUTPUT to the rheostat: 1 = + (up to 394 V), 2 = -", "P"),
    # gate drive (next to Q1)
    ("U20", "DIP8", "TLP250H", {2: "leda", 3: "ledk", 5: "GND", 6: "gd", 8: "p12"}, "gate driver; LED driven from the control board", "P"),
    ("CG1", "CC", "100nF", {1: "p12", 2: "GND"}, "TLP250H pin 8 to pin 5, at the chip (datasheet)", "P"),
    ("CG2", "CE", "10uF 25V", {"+": "p12", "-": "GND"}, "", "P"),
    ("RG", "R", "10R", {1: "gd", 2: "gate"}, "gate resistor", "P"),
    ("RGS", "R", "10k", {1: "gate", 2: "GND"}, "gate pull-down", "P"),
    ("DZG", "DZ", "15V zener 0.5W", {"A": "GND", "K": "gate"}, "gate-source spike clamp", "P"),
    # output sense and OVP sense: high-voltage tops on this board, low ends go to the control board
    ("RT1", "R", "470k 0.1%", {1: "vo", 2: "vs1"}, "output-sense top (3 x 470k, each 127 V)", "P"),
    ("RT2", "R", "470k 0.1%", {1: "vs1", 2: "vs2"}, "", "P"),
    ("RT3", "R", "470k 0.1%", {1: "vs2", 2: "vfb"}, "", "P"),
    ("RO1", "R", "470k 0.1%", {1: "vo", 2: "o1"}, "OVP-sense top (separate divider)", "P"),
    ("RO2", "R", "470k 0.1%", {1: "o1", 2: "o2"}, "", "P"),
    ("RO3", "R", "470k 0.1%", {1: "o2", 2: "ovpa"}, "", "P"),
    ("RJ1", "R", "499k", {1: "vo", 2: "jp1a"}, "bring-up mode JP1: 2 x 499k across the sense top -> setpoint 151 V", "P"),
    ("RJ2", "R", "499k", {1: "jp1a", 2: "jp1b"}, "", "P"),
    ("JP1", "JMP", "2-pin header + jumper", {1: "jp1b", 2: "vfb"}, "FIT ONLY for the 72 V DC bring-up", "P"),
    # boost board <-> control board (8 wires)
    ("JPC1", "TB4", "4-way 5.08 mm screw terminal", {1: "p12", 2: "GND", 3: "leda", 4: "ledk"}, "to control JCP1 (gate-driver supply and LED)", "P"),
    ("JPC2", "TB4", "4-way 5.08 mm screw terminal", {1: "vfb", 2: "ovpa", 3: "bneg", 4: "GND"}, "to control JCP2 (sense taps; twist 3 + 4: shunt sense pair)", "P"),

    # ================================ CONTROL BOARD ================================
    ("JCM", "TB4", "4-way 5.08 mm screw terminal", {1: "p12", 2: "GND", 3: "go", 4: "vsin"}, "from mains board JMC: 12 V in, GO out, mains shape in", "C"),
    ("JCP1", "TB4", "4-way 5.08 mm screw terminal", {1: "p12", 2: "GND", 3: "leda", 4: "ledk"}, "to boost board JPC1", "C"),
    ("JCP2", "TB4", "4-way 5.08 mm screw terminal", {1: "vfb", 2: "ovpa", 3: "bneg", 4: "GND"}, "from boost board JPC2", "C"),
    # supplies
    ("CC1", "CE", "470uF 25V", {"+": "p12", "-": "GND"}, "12 V bulk on the control board", "C"),
    ("CC2", "CC", "100nF", {1: "p12", 2: "GND"}, "", "C"),
    ("PM1", "SIP7", "MPE-12D15", {1: "p12", 2: "GND", 5: "n15", 6: "GND", 7: "p15"}, "+-15 V for the op-amps, AD633 and TL431s (0 V tied to GND)", "C"),
    ("CC3", "CE", "10uF 25V", {"+": "p12", "-": "GND"}, "MPE input", "C"),
    ("CC4", "CE", "10uF 25V", {"+": "p15", "-": "GND"}, "", "C"),
    ("CC5", "CE", "10uF 25V", {"+": "GND", "-": "n15"}, "", "C"),
    ("CC6", "CC", "100nF", {1: "p15", 2: "GND"}, "", "C"),
    ("CC7", "CC", "100nF", {1: "GND", 2: "n15"}, "", "C"),
    # references (two separate TL431B on purpose)
    ("U7", "TL431", "TL431B", {"K": "ref1", "R": "ref1", "A": "GND"}, "REF1 2.495 V: sets the output voltage", "C"),
    ("RR1", "R", "4.7k", {1: "p15", 2: "ref1"}, "REF1 bias 2.7 mA", "C"),
    ("U8", "TL431", "TL431B", {"K": "ref2", "R": "ref2", "A": "GND"}, "REF2 2.495 V: protection only", "C"),
    ("RR2", "R", "4.7k", {1: "p15", 2: "ref2"}, "REF2 bias", "C"),
    # voltage loop (U1A) and soft start
    ("U1", "DIP8", "TL072", {1: "vea", 2: "vfb", 3: "ss", 4: "n15", 5: "GND", 6: "can", 7: "ca", 8: "p15"},
     "A = voltage amp, B = current amp", "C"),
    ("CU1", "CC", "100nF", {1: "p15", 2: "GND"}, "", "C"),
    ("CU2", "CC", "100nF", {1: "GND", 2: "n15"}, "", "C"),
    ("RB0", "R", "9.1k 0.1%", {1: "vfb", 2: "b1"}, "output-sense bottom: 9.1k + 220 + 1k trimmer = 343-380 V", "C"),
    ("RB3", "R", "220R 0.1%", {1: "b1", 2: "b2"}, "", "C"),
    ("VR1", "TRIM", "1k multi-turn 3296W", {1: "b2", 2: "GND", 3: "GND"}, "SETPOINT trimmer (wiper tied to pin 3): 360 V at about 520 ohm", "C"),
    ("RZ", "R", "220k", {1: "vfb", 2: "za"}, "voltage-loop zero", "C"),
    ("CZ", "CF", "330nF film", {1: "za", 2: "vea"}, "", "C"),
    ("CPV", "CF", "27nF film", {1: "vfb", 2: "vea"}, "voltage-loop pole", "C"),
    ("DZ1", "DZ", "6.8V zener", {"A": "zm", "K": "vea"}, "VEA clamp, back-to-back with DZ2", "C"),
    ("DZ2", "DZ", "2.4V zener", {"A": "zm", "K": "vfb"}, "", "C"),
    ("RSS", "R", "100k", {1: "ref1", 2: "ss"}, "soft start", "C"),
    ("CSS", "CF", "3.3uF 63V film", {1: "ss", 2: "GND"}, "soft start tau 0.33 s (changed from 10 uF 2026-12-23); film for low leakage", "C"),
    ("DSS", "D", "1N4148", {"A": "ss", "K": "ssr"}, "resets the soft start while GO is low", "C"),
    ("RSSR", "R", "1k", {1: "ssr", 2: "go"}, "", "C"),
    # multiplier
    ("U2", "DIP8", "AD633", {1: "vea", 2: "GND", 3: "vsin", 4: "GND", 5: "n15", 6: "GND", 7: "w", 8: "p15"},
     "W = VEA x vsin / 10", "C"),
    ("CU3", "CC", "100nF", {1: "p15", 2: "GND"}, "", "C"),
    ("CU4", "CC", "100nF", {1: "GND", 2: "n15"}, "", "C"),
    ("RSB", "R", "18k", {1: "vsin", 2: "GND"}, "mains-shape divider bottom", "C"),
    ("CSB", "CC", "2.2nF", {1: "vsin", 2: "GND"}, "mains-shape filter (0.7 deg lag at 50 Hz)", "C"),
    # current loop (U1B)
    ("RMO", "R", "22k", {1: "w", 2: "can"}, "current reference in: 1.00 A per volt of W", "C"),
    ("RCI", "R", "2.2k", {1: "bneg", 2: "can"}, "shunt in", "C"),
    ("RF", "R", "3.3k", {1: "can", 2: "cf"}, "current-loop compensation", "C"),
    ("CFZ", "CC", "8.2nF", {1: "cf", 2: "ca"}, "", "C"),
    ("CFP", "CC", "1.8nF", {1: "can", 2: "ca"}, "", "C"),
    ("RDTC", "R", "4.7k", {1: "ca", 2: "dtc"}, "current amp -> TL494 DTC", "C"),
    ("DDTC", "D", "BAT85", {"A": "GND", "K": "dtc"}, "DTC clamp (negative)", "C"),
    ("DZ3", "DZ", "4.7V zener", {"A": "GND", "K": "dtc"}, "DTC clamp 4.7 V", "C"),
    # TL494
    ("U3", "DIP16", "TL494", {1: "GND", 2: "p5", 4: "dtc", 5: "ct", 6: "rt", 7: "GND", 8: "p12", 9: "eout", 10: "eout",
                              11: "p12", 12: "p12", 13: "GND", 14: "p5", 15: "p5", 16: "GND"},
     "PWM 50 kHz, DTC = PWM input; own error amps disabled (1,16 GND; 2,15 REF); pin 13 GND = parallel outputs", "C"),
    ("RT", "R", "9.1k 1%", {1: "rt", 2: "GND"}, "oscillator", "C"),
    ("CT", "CC", "2.2nF C0G", {1: "ct", 2: "GND"}, "oscillator (C0G / NP0 or film)", "C"),
    ("CU5", "CC", "100nF", {1: "p12", 2: "GND"}, "TL494 VCC", "C"),
    ("CU6", "CC", "100nF", {1: "p5", 2: "GND"}, "TL494 5 V REF bypass", "C"),
    ("RLED", "R", "1k", {1: "eout", 2: "leda"}, "TLP250H LED current 7.7-9.6 mA", "C"),
    ("QE", "TO92", "BC547", {"C": "ledk", "B": "qeb", "E": "GND"}, "LED_EN switch in the TLP250H LED return", "C"),
    ("RQE1", "R", "10k", {1: "led_en", 2: "qeb"}, "", "C"),
    ("RQE2", "R", "10k", {1: "qeb", 2: "GND"}, "keeps QE off when LED_EN is pulled to ~1 V through a diode", "C"),
    # fault PNP -> DTC
    ("RFP", "R", "10k", {1: "p5", 2: "fault_n"}, "FAULT_N pull-up", "C"),
    ("CFN", "CC", "2.2nF", {1: "fault_n", 2: "GND"}, "stretches each trip to ~1 switching period", "C"),
    ("QF", "TO92", "BC557", {"C": "qc", "B": "qb", "E": "p5"}, "FAULT_N low -> DTC to ~4 V (duty 0)", "C"),
    ("RQB", "R", "10k", {1: "qb", 2: "fault_n"}, "", "C"),
    ("RQC", "R", "220R", {1: "qc", 2: "qd"}, "", "C"),
    ("DQ", "D", "1N4148", {"A": "qd", "K": "dtc"}, "", "C"),
    # comparators (LM393 on 12 V)
    ("U4", "DIP8", "LM393", {1: "fault_n", 2: "ovpa", 3: "dyp", 4: "GND", 5: "latp", 6: "ovpb", 7: "latch", 8: "p12"},
     "A = 388 V dynamic stop, B = 394 V latch", "C"),
    ("U5", "DIP8", "LM393", {1: "fault_n", 2: "GND", 3: "nocp", 4: "GND", 5: "bop", 6: "ref2", 7: "bo", 8: "p12"},
     "A = cycle-by-cycle current limit, B = brown-out", "C"),
    ("U6", "DIP8", "LM393", {1: "uv", 2: "ref2", 3: "uvp", 4: "GND", 5: "tmr", 6: "ref2", 7: "go", 8: "p12"},
     "A = 12 V under-voltage, B = GO timer", "C"),
    ("CU7", "CC", "100nF", {1: "p12", 2: "GND"}, "U4 supply", "C"),
    ("CU8", "CC", "100nF", {1: "p12", 2: "GND"}, "U5 supply", "C"),
    ("CU9", "CC", "100nF", {1: "p12", 2: "GND"}, "U6 supply", "C"),
    # OVP divider bottom (0.1 %): 196 ohm between the taps, 8.87k + 118 to ground
    ("RX", "R", "196R 0.1%", {1: "ovpa", 2: "ovpb"}, "between the 388 V and 394 V taps", "C"),
    ("RY1", "R", "8.87k 0.1%", {1: "ovpb", 2: "ry"}, "", "C"),
    ("RY2", "R", "118R 0.1%", {1: "ry", 2: "GND"}, "swap for a larger value if the latch calibrates above 398 V", "C"),
    # dynamic OVP hysteresis
    ("RDH1", "R", "4.7k", {1: "ref2", 2: "dyp"}, "", "C"),
    ("RDH2", "R", "750k", {1: "fault_n", 2: "dyp"}, "388 V stop / 383.1 V restart", "C"),
    # OVP latch + ~1.35 s arming (fixed 2026-12-23, see section 8.6 of the design report)
    ("RLP", "R", "10k", {1: "ref2", 2: "latp"}, "", "C"),
    ("RLPU", "R", "10k", {1: "p12", 2: "latch"}, "", "C"),
    ("DLAT", "D", "1N4148", {"A": "latp", "K": "latm"}, "latch feedback", "C"),
    ("QL", "TO92", "BC547", {"C": "latm", "B": "qlb", "E": "latch"}, "latch enable: conducts once LEN > ~8.9 V (~1.3 s after power-up)", "C"),
    ("RQL", "R", "10k", {1: "zl", 2: "qlb"}, "", "C"),
    ("RQL2", "R", "100k", {1: "qlb", 2: "latch"}, "QL base-emitter", "C"),
    ("DZL", "DZ", "8.2V zener", {"A": "zl", "K": "lz"}, "arming threshold (~9 V on LEN, arms ~1.35 s after power-up)", "C"),
    ("DLEN", "D", "1N4148", {"A": "len", "K": "lz"}, "blocks reverse path that pre-charged CLEN (latch fix)", "C"),
    ("RLEN", "R", "100k", {1: "p12", 2: "len"}, "arming timer (1M could not hold QL on)", "C"),
    ("CLEN", "CE", "10uF 25V", {"+": "len", "-": "GND"}, "", "C"),
    ("DLF", "D", "1N4148", {"A": "fault_n", "K": "latch"}, "latch -> FAULT_N", "C"),
    ("DLL", "D", "1N4148", {"A": "led_en", "K": "latch"}, "latch -> LED_EN", "C"),
    # cycle-by-cycle current limit
    ("ROC1", "R", "2.4k", {1: "bneg", 2: "nocp"}, "5.99 A", "C"),
    ("ROC2", "R", "10k", {1: "ref2", 2: "nocp"}, "", "C"),
    ("COC", "CC", "100pF", {1: "nocp", 2: "GND"}, "blanking 194 ns", "C"),
    ("DOC", "D", "BAT85", {"A": "GND", "K": "nocp"}, "clamp", "C"),
    # brown-out: precision peak detector (U9A) + divider + hysteresis
    ("U9", "DIP8", "TL072", {1: "pk", 2: "hold", 3: "vsin", 4: "n15", 5: "GND", 6: "u9b", 7: "u9b", 8: "p15"},
     "A = brown-out peak detector; B unused (follower to GND)", "C"),
    ("CU10", "CC", "100nF", {1: "p15", 2: "GND"}, "", "C"),
    ("CU11", "CC", "100nF", {1: "GND", 2: "n15"}, "", "C"),
    ("DPK", "D", "1N4148", {"A": "pk", "K": "hold"}, "", "C"),
    ("CHOLD", "CF", "1uF 63V film", {1: "hold", 2: "GND"}, "peak hold (film for low leakage)", "C"),
    ("RBO1", "R", "91k", {1: "hold", 2: "bop"}, "brown-out divider, also the hold bleed (tau 0.36 s)", "C"),
    ("RBO2", "R", "270k", {1: "bop", 2: "GND"}, "", "C"),
    ("RBOH", "R", "2.2M", {1: "bo", 2: "bop"}, "hysteresis: stop 151 / restart 161 Vrms", "C"),
    ("RBOPU", "R", "10k", {1: "p5", 2: "bo"}, "", "C"),
    ("RJP2", "R", "1k", {1: "p5", 2: "jp2a"}, "bring-up mode JP2: forces brown-out OK", "C"),
    ("JP2", "JMP", "2-pin header + jumper", {1: "jp2a", 2: "bop"}, "FIT ONLY for the 72 V DC bring-up", "C"),
    ("DBT", "D", "1N4148", {"A": "tmr", "K": "bo"}, "brown-out discharges the GO timer", "C"),
    # 12 V under-voltage
    ("RUV1", "R", "33k", {1: "p12", 2: "uvp"}, "trip at 10.73 V", "C"),
    ("RUV2", "R", "10k", {1: "uvp", 2: "GND"}, "", "C"),
    ("RUVPU", "R", "10k", {1: "p12", 2: "uv"}, "", "C"),
    ("DUT", "D", "1N4148", {"A": "tmr", "K": "uv"}, "", "C"),
    ("DUL", "D", "1N4148", {"A": "led_en", "K": "uv"}, "", "C"),
    # GO timer
    ("RTM", "R", "1M", {1: "p12", 2: "tmr"}, "GO timer ~1.1 s", "C"),
    ("CTM", "CE", "4.7uF 25V low-leakage", {"+": "tmr", "-": "GND"}, "", "C"),
    ("RGO", "R", "10k", {1: "p12", 2: "go"}, "GO pull-up", "C"),
    ("DLG", "D", "1N4148", {"A": "led_en", "K": "go"}, "GO low -> LED_EN low", "C"),
    ("RLE", "R", "10k", {1: "p12", 2: "led_en"}, "LED_EN pull-up", "C"),
    # test points
    ("TP1", "TP", "test point", {1: "GND"}, "GND", "C"),
    ("TP2", "TP", "test point", {1: "ref1"}, "REF1 2.495 V", "C"),
    ("TP3", "TP", "test point", {1: "ref2"}, "REF2 2.495 V", "C"),
    ("TP4", "TP", "test point", {1: "vea"}, "voltage-amp output", "C"),
    ("TP5", "TP", "test point", {1: "w"}, "AD633 output = current reference", "C"),
    ("TP6", "TP", "test point", {1: "ca"}, "current-amp output", "C"),
    ("TP7", "TP", "test point", {1: "vsin"}, "mains shape", "C"),
    ("TP8", "TP", "test point", {1: "go"}, "GO", "C"),
    ("TP9", "TP", "test point", {1: "fault_n"}, "FAULT_N", "C"),
    ("TP10", "TP", "test point", {1: "GND"}, "GND", "C"),
    ("TP11", "TP", "test point", {1: "ct"}, "TL494 sawtooth", "C"),
]

# off-board parts (wired to the terminals above)
OFFBOARD = [
    ("D1", "MB3510 bridge (yours)", "on the heatsink; AC terminals to mains-board JBA-1 / JBA-2, + to boost-board JBD-1, - to JBD-2"),
    ("HS1", "heatsink <= 2.5 C/W, earthed", "carries Q1, D3 (insulated pads) and D1"),
]

# nets that carry mains or output voltage: 2 free holes from any low-voltage copper, 1 free hole between two of them
HV_NETS = {"lin", "lf", "nin", "nn", "l2", "l3", "ntcm", "rbm", "pe", "lsen", "s1", "s2", "brp", "bus", "db", "vo",
           "cmid", "sw", "vs1", "vs2", "o1", "o2", "jp1a", "jp1b"}

# board-to-board wires: (from ref.pin, to ref.pin, net, wire)
WIRES = [("JMC.1", "JCM.1", "p12", "0.5 mm2"), ("JMC.2", "JCM.2", "GND", "0.5 mm2"), ("JMC.3", "JCM.3", "go", "0.25 mm2"),
         ("JMC.4", "JCM.4", "vsin", "0.25 mm2, twist with JMC.2-JCM.2"),
         ("JPC1.1", "JCP1.1", "p12", "0.5 mm2"), ("JPC1.2", "JCP1.2", "GND", "0.5 mm2"),
         ("JPC1.3", "JCP1.3", "leda", "0.25 mm2, twist with 4"), ("JPC1.4", "JCP1.4", "ledk", "0.25 mm2"),
         ("JPC2.1", "JCP2.1", "vfb", "0.25 mm2"), ("JPC2.2", "JCP2.2", "ovpa", "0.25 mm2"),
         ("JPC2.3", "JCP2.3", "bneg", "0.25 mm2, twist with 4 (shunt sense)"), ("JPC2.4", "JCP2.4", "GND", "0.25 mm2"),
         ("JBA.1", "D1 ~", "l3", "1 mm2 mains-rated"), ("JBA.2", "D1 ~", "nn", "1 mm2 mains-rated"),
         ("D1 +", "JBD.1", "brp", "1 mm2, 600 V insulation"), ("D1 -", "JBD.2", "bneg", "1 mm2")]

PART = {p[0]: p for p in PARTS}


def nets(board=None):
    """net -> list of 'ref.pin' (optionally only one board)"""
    out = {}
    for ref, kind, val, pins, note, b in PARTS:
        if board and b != board:
            continue
        for p, n in pins.items():
            out.setdefault(n, []).append(f"{ref}.{p}")
    return out


if __name__ == "__main__":
    for b in ("M", "P", "C"):
        n = nets(b)
        print(f"board {b}: {sum(1 for p in PARTS if p[5] == b)} parts, {len(n)} nets")
        single = [k for k, v in n.items() if len(v) < 2]
        print("   single-pin nets (must be interconnect or a test point):", single)
