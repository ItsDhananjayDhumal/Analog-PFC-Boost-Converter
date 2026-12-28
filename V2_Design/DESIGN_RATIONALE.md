# V2 analog PFC: what changed from the old prototype, and why

Written 2026-12-24, corrected 2026-12-26. This explains the V2 design to someone who has not followed the work: how it compares with the old
prototype, why each change was made, why each part and value was chosen, and what the simulations changed along the
way. The parts list (`BOM_V2.md`) and the bring-up guide (`BRINGUP_V2.md`) are separate build
documents and are not in the public repository. The full account is the design report (`report/REPORT_V2.md`).

**Status: designed and simulated, not built.** Every V2 performance figure below is from LTspice simulation of the
full switching circuit. Every old-prototype figure is a measurement from the project report (BTP final report,
chapter 5) unless marked otherwise.

Terms used throughout:

- **PFC (power-factor correction):** making the mains current a sine wave in step with the mains voltage, so that the
  converter looks like a plain resistor to the mains.
- **PF (power factor):** real power ÷ (rms volts × rms amps). 1.0 is perfect; a bare rectifier with a capacitor
  gives about 0.55–0.65.
- **THD (total harmonic distortion):** how far the current's shape is from a pure sine, in %.
- **CCM (continuous-conduction mode):** the inductor current never falls to zero inside a switching period.
- **Average-current-mode control:** an inner loop forces the inductor current, averaged over each switching period,
  to follow a reference; an outer loop sets the size of that reference to hold the output voltage.

## 1. The short version

The old prototype shaped the mains current correctly at low voltage, but it never regulated its output in hardware.
The AD633 multiplier did not work on the bench, so the outer voltage loop was removed. The output was set by turning
a variac, and the circuit only ran behind an isolation transformer. The best measured run was 14.36 W out at
120.69 V, with 6.2 % current THD.

V2 keeps the control idea: a CCM boost converter with average-current-mode control and a TL494 making the gate
pulses. Everything around that idea is rebuilt, so that it plugs straight into the mains and holds 340–380 V at up
to 360 W. Its protection does not depend on the control loops working.

Simulated at 220 V, 360 W, the final design gives PF 0.994 and 3.22 % THD. It reuses the old IRF840, MUR1660CT,
TLP250H, MB3510, TL494, AD633, MPE-12D15, relay and the Prototype-2 500 µH inductor.

## 2. Before and after

| | Old prototype (report hardware, Prototype 2) | V2 |
|---|---|---|
| Mains connection | Through an isolation transformer and a variac (report §5.3, §5.5.5). | Straight from the mains: 3-pin plug with earth, no transformer, no variac. |
| Output voltage | 64.31 V and 120.69 V measured, set by turning the variac. As built, the board has no voltage loop: about 1.8–1.9 × the input rms, which would be about 410–446 V on 230 V mains (our analysis of the board, 2026-12-08). | 340–380 V, regulated, set with one trimmer (360 V default). Cannot be set above 380 V. |
| Output power | 4.24 W and 14.36 W measured. | Up to 360 W (designed and simulated). |
| Current THD | 10 % (at 25.79 V in) and 6.2 % (62.31 V in), measured. | 3.22 % at 220 V, 360 W; 7.89 % at 220 V, 100 W (simulated). |
| Power factor | Not measured. Pout ÷ (V × I) = 0.87 and 0.83, which is PF × efficiency, so a lower bound on each. | 0.994 at 220 V, 360 W; 0.996 at 180 V, 380 V, 360 W; 0.968 at 220 V, 100 W (simulated). |
| Outer voltage loop | Designed with three AD633s (power estimate and shaping); removed in hardware because the multiplier did not work (report §5.5.2). | One AD633 at full scale: reference = voltage-amplifier output × mains shape ÷ 10 V. |
| Current sensing | ACS723 Hall sensor; its 2.5 V offset removed by an LM324 difference amplifier. | 0.1 Ω shunt in the power return; 1 V = 10 A. |
| Mains-shape signal | Separate 4-diode sense bridge and a 39 kΩ / 119 Ω divider. The 39 kΩ would dissipate 1.35 W at 230 V. | 2 × 1N4007 and a 3 × 390 kΩ / 18 kΩ divider; 4.71 V peak at 220 V, milliwatts of loss. |
| Op-amps and references | LM741 / LM324, offset trimmed by hand; no precision reference (the 1 V setpoint offset in the design is derived from the 15 V supply). | TL072 (JFET input, fast); two separate TL431B 2.5 V references (0.5 %). |
| Switching frequency | Report design 50 kHz; Prototype 2 ran at 200 kHz (project PPT slide 21). | 50 kHz. |
| Boost inductor | 20 mH (Prototype 1, report) / 500 µH (Prototype 2). | The same Prototype-2 500 µH, provided it passes the saturation test (inductance held to ≥ 6.0 A). |
| MOSFET / diode / driver | IRF840 (after the 95R310D7 failed), MUR1660CT, TLP250H. | Kept: IRF840, MUR1660CT with both legs in parallel, TLP250H. |
| Output capacitor | One 1000 µF / 450 V. | 2 × 1000 µF / 450 V in series: 500 µF, rated 900 V, about 190 V on each. |
| Protection | None described in the report. | 388 V stop with restart, 394 V latch, 5.99 A cycle-by-cycle current limit, brown-out (stop 151 V, restart 161 V rms), 12 V under-voltage at 10.73 V, 1.1 s start-up delay. All act on the gate driver directly. |
| Inrush at plug-in | Nothing on the report hardware (the variac raised the voltage slowly). The December 2026 add-on plan used a 47 Ω resistor with a manual bypass switch. | 2 × 5D-20 NTC (10 Ω cold), shorted by a relay 1.1 s after start; a 1N5408 charges the capacitors around the inductor. |
| Fuse, surge, EMI filter | None. | T4A fuse, 14D471K varistor, X2 and Y2 capacitors, common-mode choke, 100 µH DC-side choke. |
| Auxiliary supplies | A Rigol DP832 bench supply (report §5.3). | HLK-10M12 (12 V from the mains) and MPE-12D15 (±15 V); one plug. |
| Heatsink | A small clip-on heatsink. | One earthed heatsink, ≤ 2.5 °C/W, for MOSFET, diode and bridge (Fischer SK 04 100 SA, 1.5 °C/W). |
| Construction | Power perfboard; control first on a breadboard. | Three 10 × 15 cm perfboards (mains, boost, control), 177 parts, all generated from one netlist that is checked against the simulation. |
| Low-voltage testing | Needed a variac. | Jumper mode JP1 + JP2: the whole converter runs from 72 V DC and makes about 151 V, so every loop and protection is checked before mains. |

## 3. Why each change was made

Each change fixes a specific failure seen in the report, on the old board, or in the design review of 2026-12-21.

| # | Change | Problem it fixes | Why the fix works |
|---|---|---|---|
| C1 | **One ground for all control electronics, at the power return; a shunt resistor instead of the Hall sensor.** | Ground isolation was the critical problem in the report (§5.5.5): the sensed mains shape was corrupted until an isolation transformer was added. | With one ground there is nothing to isolate. A shunt has no 2.5 V offset drift and no Hall noise, and it gives a signal fast enough for a cycle-by-cycle current limit. |
| C2 | **Mains shape from a megohm resistor divider and two 1N4007s**, not a separate sense bridge. | The sense bridge needed current to turn its diodes on (report §5.5.4). The fix, 39 kΩ / 119 Ω, would burn 1.35 W in a small resistor at 230 V. | The divider takes microamps. Its output is a few volts, so noise does not matter. |
| C3 | **One AD633 used at full scale.** | The report's power-estimate AD633 gives at most 72 mV at full power and about 3 mV in the 120 V test, against a datasheet offset of up to ±50 mV. This is the likely reason the multiplier failed in hardware (§5.5.2); it was not proven. | Same maths as the standard analog PFC controllers (UC3854 family). At full scale the AD633's ±50 mV offset is at most 1.6 % of full current. |
| C4 | **TL072 op-amps and TL431B references.** | The LM741 is too slow for a 50 kHz current loop and needed its offset trimmed by hand. The old design had no precision reference. | TL072 is a fast JFET-input op-amp. A TL431B holds 2.5 V within 0.5 %, whatever the rails do. |
| C5 | **Hardware protection independent of the loops.** It cuts the gate driver's LED current and pulls the TL494 dead-time pin. | The report describes no protection circuit, so one failure (loop, multiplier or PWM) could push the output up unchecked. | A fault in any loop part can no longer raise the output. The over-voltage comparators use their own divider and their own reference (REF2). |
| C6 | **Automatic inrush control:** NTC, a relay across it, and a bypass diode. | A manual switch-on sequence is easy to get wrong. Without a limit, plugging in charges 500 µF from the mains peak with nothing in series. | The relay closes only when the capacitors are charged and the start-up delay is over. The inductor and boost diode never carry the inrush. |
| C7 | **EMI filter.** | No filter: the 50 kHz ripple went straight into the mains wiring and into the mains-shape signal. | X and Y capacitors, a common-mode choke and a damped DC-side choke cut the 50 kHz current in the mains from 0.301 A to 0.117 A (simulated, 220 V, 360 W). |
| C8 | **Auxiliary supplies from the mains** (HLK-10M12 and MPE-12D15). | The old control circuits ran from a laboratory bench supply, which a charger cannot depend on. | One plug. The HLK-10M12 is isolated, so its 0 V can sit on the power return (C1). |
| C9 | **Low-voltage bring-up mode** (JP1, JP2). | Without a variac there was no way to test the closed loop at a safe voltage. | JP1 drops the setpoint to about 151 V and JP2 holds the brown-out "OK", so the converter runs from 72 V DC. If JP1 is left in on mains the converter just idles (the mains peak is above 151 V). |

**Why 360 W, 340–380 V and 50 kHz:**

- **Output voltage.** A boost converter can only regulate above the mains peak: 311 V at 220 V rms. That puts the
  bottom of the range at 340 V. The 400 V hard limit, with room for the protection trip points, sets the top at 380 V.
- **Power.** 360 W is what the reused parts carry with margin. The IRF840 dissipates 9.2 W worst case (180 V in,
  380 V out). The 500 µH inductor peaks at 4.72 A, against the 5.99 A current limit and the ≥ 6.0 A saturation test.
- **Switching frequency.** At 100 kHz the IRF840 and MUR1660CT would heat to 21.9 W worst case, against 14.5 W at
  50 kHz (`loss_calc.py`).
- **Input range.** Full power is designed at 180 V rms, the worst case for current, because Indian mains sags and
  swells well beyond ±10 %.

## 4. Why each part and value

Sheet = the schematic sheet the part is on (`schematic/SCH_*`). "Reused" = taken from the previous prototypes.

### Mains board (sheet M1)

| Part | Choice | Why |
|---|---|---|
| F1 | T4A time-lag fuse | Input current is at most 2.15 A rms (180 V, 360 W). Plug-in I²t through the NTC is 3.5 A²s, and the worst dropout surge 7 A²s, against a melting I²t of about 47–69 A²s for a T4A. |
| RV1 | 14D471K varistor | Absorbs mains spikes. Its 300 V AC rating is above 265 V, so it never conducts in normal use. |
| CX1, RB1, RB2 | 0.1 µF X2; 2 × 330 kΩ bleed | Differential-mode filter. Simulation cut it from 2 × 0.47 µF: their 50 Hz current lowered the light-load PF, and with the choke leakage they amplified the 50 kHz ripple. The bleed empties CX1 in τ = 66 ms after unplugging. |
| L1, CY1, CY2 | Würth 744824101 common-mode choke (1 mH, 10 A); 2 × 2.2 nF Y2 to earth | Common-mode filter. The Y capacitors need the earth wire. |
| PS1 | HLK-10M12, fed before the NTC | Its 12 V has to exist before the relay closes. Load is about 2.4 W of its 10 W. |
| NTC1, NTC2 | 2 × 5D-20 in series (10 Ω cold) | Inrush peak 37.5 A at 265 V. They absorb about 35 J per plug-in, 17.6 J each; the Hongzhi 5D-20 sheet allows 820 µF at 240 V AC (about 47 J). |
| K1, QK1 | JQX-102F-P relay (reused), switched by a 2N7000 | Shorts the NTCs once GO is high, so they carry no running current. Opens on brown-out or loss of 12 V. |
| DSL, DSN, RS1–RS3 | 2 × 1N4007 from L and N, 3 × 390 kΩ | Mains-shape and brown-out sense, taken before the NTC (see change 1 in section 5). |
| D1 (off-board) | MB3510 bridge (reused), on the heatsink | 3.9 W worst case. Surge rating 400 A / 664 A²s, against 163 A / 7.0 A²s worst simulated. |

### Boost board (sheet P1)

| Part | Choice | Why |
|---|---|---|
| LDC, RPDC | Würth 7447070 100 µH 6 A toroid; 100 Ω 1 W across it | Blocks the 50 kHz ripple from the mains. It sits on the DC side so that the plug-in charging path (D2) does not pass through it. Its inductance falls to about 55 µH at 4 A (datasheet curve); re-simulated with that fall, PF is within 0.001 of an ideal choke. It carries at most 3.50 A peak and 2.10 A rms, against a 6 A rating and 35 mΩ. RPDC damps the choke's resonance and dissipates 0.085 W at most. |
| CBUS | 1 µF 450 V film, from the choke output to bridge − | Supplies the inductor's 50 kHz ripple. Its − end is on the bridge side of the shunt, so the shunt sees the full inductor current, which the current limit needs. |
| CDB, RDB | 0.22 µF + 68 Ω across CBUS | Damps the filter. 68 Ω is the best-damped value for 0.22 µF. RDB dissipates 0.23 W at most. |
| D2 | 1N5408, bridge + to output +, branded with 200 A surge rating | Charges the output capacitors at plug-in and after a dropout without going through the choke, the inductor or the boost diode. The worst surge uses about 4 % of a 200 A part's rating. |
| L2 | The Prototype-2 500 µH inductor | Peak 4.72 A, 2.34 A rms worst case. It must keep its inductance to ≥ 6.0 A, above the 5.99 A current limit (a pulse test, not done yet). |
| Q1 | IRF840 (reused), insulated on the heatsink | 500 V rating against a 394 V maximum. 9.2 W worst case at 50 kHz. |
| RG, RGS, DZG | 10 Ω gate resistor, 10 kΩ gate–source, 15 V zener | RG sets the gate current to 1.2 A peak (TLP250H limit ±2.0 A). RGS holds the MOSFET off when the driver is unpowered. DZG clamps gate spikes. |
| D3 | MUR1660CT (reused), both legs in parallel | 600 V, 8 A per leg, 50–60 ns recovery. 1.4 W. |
| RSH | 0.1 Ω 3 W, metal-film or metal-element preferred | 0.46 W dissipation. Pin 1 is the star point where every ground meets, which keeps switching currents out of the shunt signal. A wirewound part adds a spike to the current signal. |
| C1, C2, RBAL1, RBAL2 | 2 × CD296 1000 µF / 450 V (reused) in series; 100 kΩ 2 W across each | About 190 V on each capacitor, and a 900 V rating in series. Ripple 1.47 A rms worst case, 3.18 V peak at 360 W. RBAL keeps the two sharing equally and discharges the output from 380 V to 50 V in about 203 s. |
| CHF | 0.1 µF 630 V film, at D3's cathode and Q1's source | A short path for the switching current, which keeps the turn-off spike small. |
| RT1–RT3, RO1–RO3 | 470 kΩ 0.1 % | Tops of the output-sense and over-voltage dividers. 0.1 % parts keep the 394 V latch within 390–398 V worst case; with 1 % parts it would be 376–407 V. |
| U20 | TLP250H (reused) | ±2.0 A peak, 10–30 V supply. Isolation is no longer needed but does no harm. Stopping its LED current stops the gate pulses whatever the TL494 does. |
| RJ1, RJ2, JP1 | 2 × 499 kΩ with a jumper | Bring-up only: drops the setpoint to about 151 V. |

### Control board (sheets C1–C5)

| Part | Choice | Why |
|---|---|---|
| U7, U8 (C1) | Two TL431B references, one for the loop (REF1) and one for protection (REF2) | Separate on purpose. If one shared reference drifted high, the output and the over-voltage trip would both rise together, and one fault would defeat both. |
| PM1 (C1) | MPE-12D15 (reused), ±15 V | Load about 22 mA on +15 V and 17 mA on −15 V, against ±34 mA available. |
| RB0, RB3, VR1 (C2) | 9.1 kΩ + 220 Ω 0.1 % and a 1 kΩ multi-turn trimmer | Setpoint range 343–380 V. Even at its end stop the trimmer cannot set more than 380 V. |
| U1A, RZ, CZ, CPV, DZ1, DZ2 (C2) | TL072 voltage amplifier; 220 kΩ + 330 nF with 27 nF; 6.8 V + 2.4 V zener clamp | Crossover 6–12 Hz with 57–59° phase margin across 180–265 V. It passes only 4 % of the 100 Hz ripple, so the current reference stays clean (0.8–1.8 % third harmonic from the ripple). The clamp keeps its output within the AD633's ±10 V input range and stops wind-up. |
| RSS, CSS, DSS, RSSR (C2) | 100 kΩ, 3.3 µF soft start, reset while GO is low | Switching starts 0.57 s (220 V) to 1.23 s (265 V) after GO, and the output reaches its setpoint smoothly. |
| U2, RSB, CSB (C2) | AD633; mains shape filtered by 18 kΩ / 2.2 nF | One multiplier at a large signal level. The filter's lag at 50 Hz is 0.7°, which is harmless. |
| U1B, RMO, RCI, RF, CFZ, CFP (C2) | TL072 current amplifier; 22 kΩ / 2.2 kΩ inputs; 3.3 kΩ + 8.2 nF with 1.8 nF | 1.00 A of inductor current per volt of reference. Gain 1.5, under the 1.58 at which a 400 µH inductor would oscillate at half the switching frequency. Crossover 5.4–6.0 kHz. |
| U3, RT, CT, RDTC, DDTC, DZ3 (C5) | TL494 (reused), 9.1 kΩ / 2.2 nF → 50.0 kHz, driven through the dead-time pin (DTC) | DTC is a high-impedance input (under 10 µA) with about the same 0–3.3 V control range as the feedback pin, which takes at most 0.3 mA. The BAT85 and 4.7 V zener keep the pin in range. |
| U4–U6 (C3, C4) | 3 × LM393 comparators on 12 V | Open-collector outputs wire-OR onto the shared control lines FAULT_N, LED_EN and GO. |
| RX, RY1, RY2, RDH1, RDH2 (C3) | Over-voltage taps 196 Ω / 8.87 kΩ / 118 Ω (0.1 %), 4.7 kΩ / 750 kΩ hysteresis | 388.0 V stop and 383.1 V restart (automatic), 394.0 V latch (unplug to reset). Worst-case spread 384–391 V and 390–398 V. If the measured latch point comes out high, RY2 can be swapped (8.87 kΩ stays, RY2 is chosen from the measured trip point). |
| QL, RLEN, CLEN, DLEN, DZL (C3) | Latch arming timer, 100 kΩ / 10 µF | At plug-in the capacitors reach the mains peak while REF2 is still rising, which would latch at once. The latch is therefore armed about 1.35 s after power-up; the 388 V stop works from the first moment. |
| ROC1, ROC2, COC, DOC (C3) | Current limit: shunt via 2.4 kΩ against REF2 via 10 kΩ; 100 pF blanking | Trips at 5.99 A every switching cycle (normal peak 4.72 A). The 100 pF ignores the 194 ns turn-on spike. |
| U9, DPK, CHOLD, RBO1, RBO2, RBOH (C4) | Precision peak detector; 91 kΩ / 270 kΩ divider (also the bleed); 2.2 MΩ hysteresis | Brown-out stop 151 V, restart 161 V rms. Between 100 Hz peaks the hold sags 2.7 %, so it never false-trips at 180 V full load. |
| RUV1, RUV2 (C4) | 33 kΩ / 10 kΩ against REF2 | 12 V under-voltage at 10.73 V, above the TLP250H's own 7.5–9.5 V cut-off. |
| RTM, CTM (C4) | 1 MΩ into 4.7 µF low-leakage | GO about 1.1 s after mains and 12 V are good. Gives the NTC time to charge the capacitors before the relay closes. |
| QE, QF (C5) | BC547 in the TLP250H LED return, BC557 on DTC | Two independent ways to stop the gate: QE cuts the LED current, QF forces duty to 0. |
| Heatsink | ≤ 2.5 °C/W, earthed; MOSFET and diode on insulating pads | 14.5 W worst case for Q1 + D3 + D1. The calculation needs ≤ 3.2 °C/W at 40 °C ambient, so 2.5 °C/W leaves margin for the estimates. |

## 5. What the simulations changed (before → after)

The simulations ran the full switching circuit in LTspice across 180–265 V, 50–360 W and 340–380 V, plus plug-in, load
steps, faults and dropouts. These changes came out of it. All are applied in the schematics and the parts list.

| # | Change | Before | After |
|---|---|---|---|
| 1 | Mains-shape and brown-out sense moved before the NTC | Sensed behind the NTC: at 180 V with full load the NTC drop pulled the sensed mains down to about 156 V rms, so the brown-out never released and start-up deadlocked. | Sensed from L and N through 2 × 1N4007, before the NTC: 180 V full-load start-up works (case s01 passes). |
| 2 | Brown-out divider | 41.2 kΩ / 100 kΩ plus a 1 MΩ bleed; 7.8 % hold sag between peaks; GO reset every mains cycle at 180 V full load; trip 160 / 169 V rms. | 91 kΩ / 270 kΩ, the divider doubling as the bleed; 2.7 % sag; trip 151 / 161 V rms. |
| 3 | Soft-start capacitor | 10 µF: switching began 1.6–3.3 s after GO; setpoint not reached 4.5 s after plug-in. | 3.3 µF: switching 0.57–1.23 s after GO; within 1 % of 360 V 2.38 s after plug-in, 364.8 V peak. |
| 4 | Input filter | 2 × 0.47 µF X2, no DC choke. At 220 V, 360 W: PF 0.979, 0.301 A of 50 kHz current in the mains. At 220 V, 100 W: PF 0.872. Undamped: could amplify the ripple up to 1.7× on some mains. | 0.1 µF X2, 100 µH DC choke with 100 Ω, damped CBUS. At 220 V, 360 W: PF 0.994, 0.103 A. At 220 V, 100 W: PF 0.962. |
| 5 | 1 mH AC-side choke: tried, rejected | – | When the relay closed at 265 V the choke drove the output from 289 V to 394 V in 2.5 ms with the switch off, tripping the latch (case f03). |
| 6 | Filter damper | 0.47 µF + 22 Ω: THD 14.7 % (265 V, 100 W) and 9.3 % (220 V, 100 W). | 0.22 µF + 68 Ω: 12.4 % and 7.9 %; PF 0.935 → 0.944 and 0.962 → 0.968. Stable on a weak 200 µH mains. |
| 7 | Latch-arming circuit (transistor-level bench test) | 1 MΩ / 1 µF: the latch released itself about 84 ms after tripping, and the arming delay did not work because of a reverse charging path. | 100 kΩ / 10 µF plus blocking diode DLEN: no latch from an over-voltage at 0.5 s or 1.0 s; latches from 1.4 s on and holds until unplugged. |
| 8 | Gate-driver output pin | Pin 7. | Pin 6: pin 7 is not connected on the TLP250H (Toshiba pin table). |
| 9 | DC choke as a real part | Ideal 100 µH: PF 0.995, 0.107 A at 50 kHz (220 V, 360 W). | Würth 7447070 with its inductance falling with current: PF 0.994, 0.117 A. All five corners within 0.001 PF of the ideal choke. |

**Decided against: a mains-dropout detector.** A 45–85 ms dropout does not trip the brown-out, so the relay stays
closed. When the mains returns, the 1N5408 and the bridge carry a surge of up to 163 A, 7.0 A²s. That uses about 4 %
of the 1N5408's 200 A rating, about 1 % of the MB3510's, and does not blow the T4A fuse. A detector would turn every
50 ms flicker into a roughly 2.4 s output blackout and add parts, to guard against a stress the parts already carry.

## 6. Final simulated performance

| Case | PF | THD | 50 kHz current in mains |
|---|---|---|---|
| 220 V in, 360 V out, 360 W | 0.994 | 3.22 % | 0.117 A |
| 180 V in, 380 V out, 360 W | 0.996 | 2.33 % | 0.141 A |
| 180 V, 380 V, 360 W, weak mains (200 µH) | 0.997 | 2.37 % | 0.098 A |
| 220 V, 360 V, 100 W | 0.968 | 7.89 % | 0.060 A |
| 265 V, 380 V, 100 W | 0.943 | 12.36 % | 0.066 A |

Transients and faults (see change 7 above for the latch circuit):

| Test | Result |
|---|---|
| Plug-in, 220 V, 360 W | Within 1 % of 360 V 2.38 s after plug-in, 364.8 V peak. Mains peak 18.5 A. |
| Load step 20 → 360 W at 180 V | Dip to 329.9 V, back within 1 % of 360 V 0.15 s after the step. Inductor peak 5.18 A, under the 5.99 A limit. |
| Output-sense resistor opens | The 388 V stop holds the output at 379–389 V. |
| Same, with the 388 V stop disabled | The latch trips at 394.0 V and holds. Never above 400 V. |
| Mains 220 → 150 V for 0.4 s | Brown-out stops the converter, which restarts and is back within 1 % of 360 V 0.2 s after the mains returns. |
| 72 V DC bring-up mode | Within 1 % of 151 V 2.64 s after switch-on. |

Two corners miss the targets set at the start (PF > 0.98 and THD < 10 % from 100 W up): 220 V, 100 W (PF 0.968)
and 265 V, 100 W (PF 0.943, THD 12.4 %). The cause is the 50 Hz current of the filter capacitors, which is a large
share of the line current at light load; the control loop is not the cause. Every harmonic stays within 13 % of the
IEC 61000-3-2 Class A limits, so this is a figure-of-merit shortfall, not a compliance problem.

## 7. Considered and not used

| Option | Why not |
|---|---|
| Critical-conduction mode | Suits a cheap diode, but at 360 W the peak current doubles to about 6 A. |
| Three-level boost | Not needed at a 360 V output. |
| Bridgeless boost | More parts and harder current sensing. |
| Mains-voltage feedforward (Vrms²) | Loop gain changes 2.2× across 180–265 V. A conservative voltage-loop bandwidth handles that; simulation confirmed stability at both ends. |
| IR2110 gate driver (for its shutdown pin) | Withdrawn on 2026-12-21: the TLP250H from the previous prototype does the job, with shutdown made by cutting its LED current. |
| 100 kHz switching | 21.9 W of semiconductor heat against 14.5 W at 50 kHz. |
| 1 mH AC-side filter choke | Over-voltage when the relay closes (section 5, change 5). |
| Mains-dropout detector | See the end of section 5. |
