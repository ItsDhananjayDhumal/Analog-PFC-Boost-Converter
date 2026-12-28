# Analog-Controlled Boost PFC Converter with Direct Mains Input: Design Report (Version 2)

## Abstract

Power-factor correction (PFC) makes a mains-powered converter draw a sine-wave current in step with the mains voltage. This report describes the second version (V2) of a fully analog boost PFC converter, intended as the front end of an electric-vehicle on-board charger. The previous version [1] showed that its analog current loop could shape the mains current, at up to 14.36 W. Its multiplier did not work in hardware, its voltage loop was removed, and it needed an isolation transformer and an autotransformer to run.

V2 keeps the idea of average-current-mode control with standard analog chips and redesigns almost everything around it. It is designed to plug directly into 180–265 V AC mains and hold an adjustable 340–380 V DC output at up to 360 W, using one AD633 multiplier at a large signal level, a shunt resistor for current sensing, and protection circuits that act without the control loops. An over-voltage latch, on its own sense divider and reference, keeps the output below 400 V.

The complete switching circuit was simulated in LTspice. At 220 V input, 360 V output and 360 W, the simulated power factor is 0.994 and the current distortion 3.2 %. The output returns to within 1 % of its setpoint 0.15 s after a 20 → 360 W load step at 180 V, and stays below 400 V in both simulated sensing faults. Schematics, three perfboard layouts, a parts list and a staged test plan are complete. **V2 has not been built. All V2 performance figures in this report are simulated or calculated, not measured.**

**Keywords:** power-factor correction, boost converter, average-current-mode control, analog control, total harmonic distortion, EV on-board charger.

## Terms and abbreviations

| Term | Meaning |
|---|---|
| Boost converter | A switching circuit that raises a DC voltage, using an inductor, a switch and a diode |
| Brown-out | Mains voltage too low for safe operation |
| CCM | Continuous conduction mode: the inductor current does not fall to zero within a switching period |
| Crossover frequency | The frequency at which a loop's gain is 1; roughly how fast the loop can react |
| DTC | Dead-time control, a pin of the TL494 that limits the switch's on-time |
| EMI | Electromagnetic interference: here, switching noise sent back into the mains |
| GO | The logic signal that allows the converter to start |
| Latch | A circuit that stays tripped until power is removed |
| NTC | A resistor whose resistance falls as it heats up; used to limit the plug-in current surge |
| OCP, OVP | Over-current protection, over-voltage protection |
| PF | Power factor: real power divided by (rms voltage × rms current). 1 is ideal |
| Phase margin | How far a feedback loop is from oscillating, in degrees |
| PWM | Pulse-width modulation: controlling power by the fraction of time the switch is on |
| Shunt | A low-value resistor used to measure current |
| THD | Total harmonic distortion: how far a waveform is from a pure sine, in % |

## 1 Introduction

### 1.1 Why power-factor correction is needed

A plain rectifier with a smoothing capacitor draws current only near the peaks of the mains voltage. These short pulses contain harmonics (currents at multiples of 50 Hz) that heat wiring and transformers without delivering useful power. IEC 61000-3-2 limits the harmonics of equipment drawing up to 16 A per phase [6]. An EV on-board charger therefore starts with a PFC stage, usually a boost converter, that shapes the current into a sine wave and supplies a steady DC voltage to the isolated DC–DC stage after it.

### 1.2 What the previous version achieved

The previous project [1] designed a dual-loop analog controller. An AD633 multiplier estimated the output power, a second one shaped the current reference, and a TL494 generated the switching pulses. In simulation it regulated 450 V and 600 V from 230 V mains with a THD below 2 %. Table 1.1 lists what was measured in hardware.

**Table 1.1:** Measured results of the previous prototype [1, Table 5.4]

| Quantity | 60 V test | 120 V test |
|---|---|---|
| Source voltage (rms) | 25.79 V | 62.31 V |
| Source current (rms) | 189.82 mA | 276.19 mA |
| Output voltage | 64.31 V | 120.69 V |
| Output power | 4.24 W | 14.36 W |
| Current THD | 10 % | 6.2 % |
| Output power ÷ input volt-amperes (PF × efficiency) | 0.87 | 0.83 |

The inner current loop worked. The hardware work also met five problems, and these shaped V2:

1. The AD633 outputs were distorted, so the multiplier-based reference and the voltage loop were removed. The output voltage was then set by hand with the autotransformer [1, §5.5.2].
2. The first mains-shape divider (324 kΩ / 1 kΩ) passed too little current to turn on its rectifier diodes. The replacement (39 kΩ / 119 Ω) cured that [1, §5.5.4], but would dissipate about 1.35 W at 230 V.
3. The autotransformer broke the separation between the mains ground and the circuit ground, corrupting the sensed mains shape. An isolation transformer was added [1, §5.5.5].
4. The original MOSFET (95R310D7) behaved abnormally and was replaced by an IRF840 [1, §5.5.1].
5. The LM741 offset had to be trimmed by hand, and the op-amp output needed a Zener clamp [1, §5.5.3].

The report describes no fuse, mains filter or protection circuit on the prototype, and it lists operation at full mains voltage, power-factor measurement and load-step tests as future work.

### 1.3 Why the multiplier probably failed

The old design scaled the output voltage by 1/200, turned the output current into a voltage through the current-sensor scaling, and multiplied the two in an AD633, which divides its product by 10 V. The result is a very small voltage, listed in Table 1.2. The AD633 datasheet allows an output offset (an error present even with zero input) of up to ±50 mV [9].

**Table 1.2:** Size of the old power-estimate signal, calculated from the scaling in [1]

| Operating point | Ideal multiplier output | Offset allowed by the datasheet |
|---|---|---|
| 600 V, 360 W (old design target) | 72 mV | up to ±50 mV |
| 450 V, 202 W (old design target) | 40.5 mV | up to ±50 mV |
| 120 V test | 2.9 mV | up to ±50 mV |
| 64 V test | 0.8 mV | up to ±50 mV |

At the voltages actually tested, the wanted signal was many times smaller than the possible error. This is a likely explanation rather than a proven one, because the old board was not re-measured. V2 avoids the problem either way: its multiplier output peaks at 3.04 V at full load on 180 V mains, where 50 mV is an error of 1.6 %.

### 1.4 Objectives of V2

1. Run directly from an ordinary 180–265 V, 50 Hz mains socket, with no transformer.
2. Regulate the output at 340–380 V (default 360 V) at up to 360 W, with a working voltage loop.
3. Never exceed 400 V at the output, including after any single fault in the voltage loop.
4. Reach PF above 0.98 and THD below 10 % from 100 W upwards, and stay within the IEC 61000-3-2 Class A limits.
5. Keep all control analog, and reuse the parts already available where they are suitable.
6. Allow every loop and protection circuit to be tested at low voltage before mains is connected.

Chapter 8 shows that objective 4 is met at 360 W but not fully at 100 W.

## 2 Background

**Topology.** PFC circuits have been surveyed extensively; García et al. [5] group them by how closely the line current must follow a sine and what that costs. The boost converter is the usual choice where a near-sinusoidal current is wanted, because its inductor is in series with the input and the input current is therefore continuous. Its output must always be above the peak of the mains.

**Average-current-mode control.** Dixon [3] describes a current loop in which an amplifier compares the *average* inductor current with a reference, rather than its peak. Todd [2] applies this to PFC controllers of the UC3854 type: a slow voltage loop sets the size of the current, a multiplier gives it the shape of the mains, and a fast current loop makes the inductor follow. V2 uses the same structure, built from separate op-amps, one AD633 and a TL494.

**Input filters.** Middlebrook [4] showed that a filter in front of a switching converter can make it unstable unless the filter is properly damped. This matters here because V2 adds a filter that the old prototype did not have (§4.5).

## 3 Specification and architecture

### 3.1 Specification

**Table 3.1:** V2 specification

| Item | Value | Reason |
|---|---|---|
| Input | 180–265 V rms, 50 Hz | Allows for a wide variation of the mains around 220–230 V; full power is designed at 180 V, the worst case for current |
| Output | 340–380 V DC, 360 V default | Must be above the mains peak (311 V at 220 V rms) and leave room for protection below 400 V |
| Absolute output limit | 400 V | Set for the project; the output capacitors are rated 2 × 450 V in series |
| Output power | up to 360 W | What the available IRF840 and inductor carry with margin |
| Switching frequency | 50 kHz | Calculated semiconductor heat is 14.5 W; at 100 kHz it would be 21.9 W |
| PF, THD (targets) | > 0.98, < 10 % from 100 W | Realistic for a discrete analog controller |
| Test load | 1 kΩ, 2 A rheostat | Available |

PFC action needs the mains peak to stay below the output with some margin. That holds up to about 245 V rms with a 360 V setpoint, and about 260 V rms with 380 V. Above that the output simply rests near the mains peak and the power factor falls. For mains that is often high, set the output nearer 380 V.

### 3.2 How the converter works

Figure 3.1 shows the three parts of the design.

![Figure 3.1: V2 architecture. Blue-grey boxes carry the power, green boxes are the control loops, and the red box is the protection.](figs/fig_architecture.png)

**Power path.** The mains passes a fuse, a surge absorber and a filter. NTC resistors limit the plug-in surge, and a relay shorts them after the capacitors have charged. A bridge rectifier feeds the boost stage (inductor, MOSFET switch and diode), which charges two capacitors in series.

**Control loops.**

1. The voltage amplifier compares the output with a 2.5 V reference. Its output sets how *large* the current should be.
2. The multiplier combines this with the rectified shape of the mains, giving a current reference that is a half-sine of the right size.
3. The current amplifier compares the reference with the measured inductor current.
4. The TL494 turns the result into 50 kHz pulses, and the gate driver switches the MOSFET.

**Protection.** Three comparator chips with their own reference watch the output voltage, inductor current, mains voltage and 12 V supply. They can stop the MOSFET in two independent ways: by forcing the PWM duty to zero, and by switching off the LED inside the gate driver.

### 3.3 Main design decisions

**Table 3.2:** What changed from the previous version, and why

| Topic | Previous version [1] | V2 | Why |
|---|---|---|---|
| Ground | Control and power grounds separated by an isolated driver and sensor; needed an isolation transformer | One ground for the control electronics and power return | Nothing is left to isolate, so the mains shape cannot be corrupted the same way |
| Current sensing | ACS723 Hall sensor with a 2.5 V offset | 0.1 Ω shunt resistor | No offset to subtract, and fast enough to limit current in every cycle |
| Current reference | Power estimate and shaping, using several AD633s at millivolt levels | Voltage-loop output × mains shape, using one AD633 at volt level | Offsets become small compared with the signal |
| Mains-shape sensing | Separate bridge and 39 kΩ / 119 Ω | Two 1N4007 and a 1.19 MΩ divider | Milliwatts instead of over a watt, and a signal of several volts |
| Op-amps | LM741 / LM324 | TL072 | Faster, and no hand trimming of offset |
| References | Setpoint offset derived from the 15 V supply | Two TL431B references (0.5 %) | The output does not move with the supply |
| Protection | None described | Independent hardware protection (Chapter 6) | A failed loop can no longer raise the output unchecked |
| Plug-in surge | Slow manual increase with the autotransformer | NTC, relay and bypass diode, automatic | Can be plugged straight in |
| Mains filter | None; listed as future work | X and Y capacitors, common-mode choke, DC-side choke | Keeps the 50 kHz ripple out of the mains |
| Control supplies | Laboratory bench supply | HLK-10M12 (12 V) and MPE-12D15 (±15 V) on board | One mains plug |

**A consequence for safety:** because V2 has no isolation transformer and one common ground, *every part of all three boards is at mains potential while it is plugged in*, including the control board. Chapter 11 sets out how it must be handled.

## 4 Power stage design

### 4.1 Input current

The worst case is full power at the lowest mains voltage. With an assumed efficiency $\eta$ of 0.93, the peak input current is

$$ I_{pk} = \frac{\sqrt{2}\,P_o}{\eta\,V_{rms}} = \frac{\sqrt{2}\times 360}{0.93\times 180} = 3.04\ \text{A} \tag{4.1}$$

which is 2.15 A rms. At 220 V it is 1.76 A rms.

### 4.2 Boost inductor

In CCM the fraction of each period for which the switch is on (the duty) follows the mains voltage $v_{in}$, and the inductor current ripple follows from it:

$$ d = 1 - \frac{v_{in}}{V_o}, \qquad \Delta i_L = \frac{v_{in}\,d}{L\,f_s} \tag{4.2}$$

The ripple is largest where $v_{in} = V_o/2$. For a 380 V output, 500 µH and 50 kHz it reaches

$$ \Delta i_{L,max} = \frac{V_o}{4\,L\,f_s} = \frac{380}{4\times 500\,\text{µH}\times 50\,\text{kHz}} = 3.8\ \text{A} \tag{4.3}$$

V2 reuses the 500 µH inductor made for the second prototype. Adding half the ripple to the average current over the mains cycle gives a peak of **4.72 A** at 180 V in, 380 V out and 360 W. The rms value is 2.34 A.

The inductor must therefore keep its inductance up to at least 6.0 A, just above the current limit of §6.2. **This has not been checked yet.** It is the first test in the build plan, and a failed test means a different inductor. The ripple is large compared with the average current, so near the mains zero crossings and at light load the current does fall to zero in each cycle. The simulations include this effect.

### 4.3 Output capacitors

Two 1000 µF, 450 V capacitors in series give 500 µF with a 900 V rating, and each carries about 190 V at most. Single-phase power pulsates at 100 Hz, so the output has a 100 Hz ripple of

$$ \Delta V_{o,pk} = \frac{P_o}{2\pi\,(100\,\text{Hz})\,C_o\,V_o} = \frac{360}{2\pi\times 100\times 500\,\text{µF}\times 360} = 3.18\ \text{V} \tag{4.4}$$

A 100 kΩ, 2 W resistor across each capacitor keeps the voltages equal. The same resistors discharge the output from 380 V to 50 V in about 203 s after unplugging. The calculated capacitor ripple current is 1.47 A rms at worst. The makers' ripple rating for these capacitors is not known, so their temperature should be checked during the first full-power run.

### 4.4 Semiconductors and heat

**Table 4.1:** Calculated semiconductor losses at 360 W and 50 kHz (`loss_calc.py`)

| Operating point | IRF840 conduction | IRF840 switching | MUR1660CT | MB3510 bridge | Total |
|---|---|---|---|---|---|
| 180 V in, 380 V out | 4.2 W | 5.1 W | 1.4 W | 3.9 W | **14.5 W** |
| 220 V in, 360 V out | 1.9 W | 4.1 W | 1.3 W | 3.2 W | **10.6 W** |

These are estimates. They combine datasheet limits with stated assumptions: on-resistance doubled when hot, 150 nC of diode recovery charge, and 1.0 V forward drops. With the MOSFET junction kept at 110 °C in a 40 °C room, the common heatsink may have a thermal resistance of at most 3.2 °C/W. V2 specifies ≤ 2.5 °C/W to leave a margin. The MOSFET and diode tabs are both at high voltage, so they are mounted on insulating pads, and the heatsink is earthed.

The IRF840 is rated 500 V. The highest voltage the design allows at the output is the 394 V latch level, which leaves about 100 V for switching spikes. A 0.1 µF film capacitor placed right next to the MOSFET and diode keeps those spikes small.

### 4.5 Mains filter

The inductor's 50 kHz ripple must not reach the mains. The first design used two 0.47 µF X2 capacitors, and simulation showed two problems with it: 0.301 A of 50 kHz current still flowed in the mains, and the capacitors drew a 50 Hz current of their own. Together these lowered the power factor to 0.979 at 360 W and 0.872 at 100 W (220 V mains).

The final filter has:

- a 100 µH choke (Würth 7447070) on the DC side of the bridge, with 100 Ω across it;
- a 1 µF film capacitor after the choke, which supplies the ripple current;
- a damper, 0.22 µF in series with 68 Ω, so that the filter cannot resonate;
- a single 0.1 µF X2 capacitor, a common-mode choke and two 2.2 nF Y2 capacitors on the mains side.

The choke is on the DC side for a reason. With a 1 mH choke on the AC side, the energy stored in it when the relay closed drove the simulated output from 289 V to 394 V in 2.5 ms with the switch off. On the DC side, the plug-in charging path bypasses the choke.

The filter was simulated with a high mains inductance of 200 µH as well, the condition under which filter resonances are most likely, and remained stable. Whether it meets a conducted-emission standard is not known: that needs a measurement with an EMI receiver.

### 4.6 Plug-in surge

Without a limiter, charging 500 µF from the mains peak would draw a very large current. Two 5 Ω NTCs in series limit the peak at 265 V to

$$ I_{surge} = \frac{\sqrt{2}\times 265}{10\ \Omega} = 37.5\ \text{A} \tag{4.5}$$

The NTCs absorb about 35 J per plug-in, shared between the two. A 1N5408 diode carries the charging current straight to the output capacitors, so neither the inductor nor the boost diode sees the surge. About 1.1 s after plug-in the relay shorts the NTCs, so they do not waste power during normal running. The T4A time-lag fuse is not stressed: the surge's $I^2t$ (its heating effect) is 3.5 A²s, against about 47–69 A²s needed to melt such a fuse.

## 5 Control design

### 5.1 Output voltage and setpoint

The output is divided by three 470 kΩ resistors in series (1.41 MΩ) and a lower branch $R_B$ made of 9.1 kΩ, 220 Ω and a 1 kΩ trimmer. The loop makes the divided voltage equal to the 2.495 V reference, so

$$ V_o = V_{ref}\left(1 + \frac{R_{top}}{R_B}\right) \tag{5.1}$$

The trimmer moves the setpoint from 343.4 V to 380.0 V. Even at its end stop it cannot ask for more than 380 V.

### 5.2 Multiplier

The rectified mains is divided by $k_s = 18/(1170+18) = 0.01515$, which gives a half-sine $v_s$ with a 4.71 V peak at 220 V. The AD633 multiplies it by the voltage-amplifier output $V_{EA}$. The resistors of the current amplifier then fix the current scale at 1.00 A per volt of multiplier output $W$:

$$ W = \frac{V_{EA}\,v_s}{10\ \text{V}}, \qquad \bar{i}_L = \frac{R_{CI}}{R_{MO}\,R_S}\,W = \frac{2.2\,\text{k}\Omega}{22\,\text{k}\Omega\times 0.1\ \Omega}\,W \tag{5.2}$$

Two Zener diodes limit $V_{EA}$ to 9.9 V. This keeps the AD633 within its ±10 V input range and limits the power the loop can ask for, as Table 5.1 shows. At higher mains voltages the current limit of §6.2 acts first.

**Table 5.1:** Multiplier operating points

| Mains (rms) | Mains-shape peak | $V_{EA}$ needed for 360 W | Loop's power limit |
|---|---|---|---|
| 180 V | 3.86 V | 7.89 V | 452 W |
| 220 V | 4.71 V | 5.28 V | 675 W |
| 265 V | 5.68 V | 3.64 V | 979 W |

### 5.3 Current loop

The current amplifier is one half of a TL072. Around the loop, with a PWM ramp $V_R$ of 3 V, the gain is

$$ T_i(s) = \frac{V_o\,R_S}{V_R\,s\,L}\cdot\frac{Z_F(s)}{R_{CI}}\cdot e^{-sT_d} \tag{5.3}$$

where $Z_F$ is the feedback network (3.3 kΩ in series with 8.2 nF, and 1.8 nF across both) and $T_d$ is the delay of the PWM comparator and gate driver, taken as 0.5 µs.

The amplifier gain cannot be chosen freely. If the amplified downslope of the inductor current is steeper than the PWM ramp, the converter oscillates at half the switching frequency [3]. With the inductance at a pessimistic 400 µH this requires

$$ G_{CA} \le \frac{V_R\,f_s\,L_{min}}{V_o\,R_S} = \frac{3\times 50\,000\times 400\,\text{µH}}{380\times 0.1} = 1.58 \tag{5.4}$$

V2 uses 3.3 kΩ / 2.2 kΩ = 1.50. The resulting crossover frequency is 6.1 kHz at 340 V output and 6.5 kHz at 380 V, with a phase margin of 34° and 36° (Figure 5.1, left). That margin is modest. It is accepted because this loop follows a smooth 100 Hz half-sine, and the switching simulations showed no sub-harmonic oscillation, including at 400 µH.

![Figure 5.1: Calculated loop responses. Left: current loop. Right: voltage loop.](figs/fig_loops.png)

### 5.4 Voltage loop

This loop is deliberately slow. The output carries a 100 Hz ripple; if the voltage amplifier passed it on, it would distort the current reference. Let $P/V_{EA}$ be the power drawn per volt of $V_{EA}$. The loop gain is

$$ T_v(s) = \eta\,\frac{V_{rms}^2\,k_s}{10\ \text{V}}\cdot\frac{1}{s\,C_o\,V_o}\cdot\frac{Z_V(s)}{R_{top}} \tag{5.5}$$

where the first factor is $P/V_{EA}$ and $Z_V$ is 220 kΩ in series with 330 nF, and 27 nF across both.

**Table 5.2:** Calculated voltage-loop results at 360 V

| Mains (rms) | Crossover | Phase margin | Third harmonic caused by the ripple |
|---|---|---|---|
| 180 V | 6.1 Hz | 58° | about 0.8 % |
| 220 V | 8.6 Hz | 59° | about 1.2 % |
| 265 V | 11.9 Hz | 57° | about 1.8 % |

The amplifier passes only 4 % of the 100 Hz ripple. The gain changes 2.2 times across the mains range, because it depends on $V_{rms}^2$. Controllers of the UC3854 type correct this with a feed-forward circuit [2]. V2 leaves it out, because the phase margin stays near 58° at both ends without it.

### 5.5 PWM and gate drive

The TL494 runs at $1/(R_T C_T)$ with 9.1 kΩ and 2.2 nF, which is 50.0 kHz. The current amplifier drives the TL494's dead-time pin (DTC) rather than its feedback pin: DTC draws under 10 µA and covers the full range from 97 % to 0 % duty, while the feedback pin may take only 0.3 mA. The TL494's own error amplifiers are disabled.

The TLP250H drives the IRF840 through 10 Ω, with a peak gate current of 1.2 A against a recommended limit of 2.0 A. Its LED receives 7.7–9.6 mA, inside the recommended 6.5–10 mA.

## 6 Protection and start-up

### 6.1 Principle

The output must stay below 400 V even when part of the control circuit fails. The protection therefore shares as little as possible with the loops: it has its own output divider, its own TL431B reference and its own comparators. If both used one reference and it drifted upwards, the output *and* the trip level would rise together.

**Table 6.1:** Protection functions

| Function | Threshold | What happens |
|---|---|---|
| Over-voltage stop | 388.0 V; restarts at 383.1 V | Duty forced to zero; restarts by itself |
| Over-voltage latch | 394.0 V | Both stop paths act; stays off until unplugged |
| Current limit | 5.99 A | Pulse ended, in every switching cycle |
| Brown-out | Stops below 151 V rms, restarts above 161 V rms | Converter stops, relay opens, soft start resets |
| 12 V supply low | 10.73 V | Converter stops, relay opens |
| Start-up delay (GO) | about 1.1 s | Nothing switches until the capacitors have charged |

With 0.1 % resistors and 0.5 % references, the worst-case spread is 384–391 V for the stop and 390–398 V for the latch. With ordinary 1 % resistors and standard TL431s the latch could trip anywhere from 382 to 407 V, which is why the precise parts are specified. At a 380 V setpoint, ripple takes the output to 383.2 V, just below the lowest possible stop level of 384 V. The setpoint must therefore be trimmed with a meter.

### 6.2 Current limit

The shunt voltage is compared with a fixed fraction of the protection reference:

$$ I_{trip} = \frac{V_{ref}}{R_S}\cdot\frac{2.4\,\text{k}\Omega}{10\,\text{k}\Omega} = \frac{0.599\ \text{V}}{0.1\ \Omega} = 5.99\ \text{A} \tag{6.1}$$

The normal peak is 4.72 A. A 100 pF capacitor makes the comparator ignore the 194 ns spike at each turn-on. The comparator, driver and MOSFET need time to act, and the current keeps rising meanwhile. **In simulated faults the peak therefore reaches about 6.9 A, and 8.75 A in one mains-dropout case.** The inductor test should record how the inductance behaves up to that level, not only at 6.0 A.

### 6.3 Latch arming

At plug-in, the capacitors charge within milliseconds while the protection reference is still rising. A latch active at that moment would trip falsely. It is therefore armed only about 1.35 s after power-up. The 388 V stop works from the start.

### 6.4 Start-up sequence

1. **Plug-in.** The capacitors charge through the NTCs and bypass diode to nearly the mains peak.
2. **About 1.1 s:** if mains and 12 V are good, GO goes high. The relay shorts the NTCs and the soft start begins.
3. **About 0.6 s (220 V) to 1.2 s (265 V) later:** the soft-start voltage passes the level that corresponds to the charged output, and switching begins.
4. The output rises smoothly to the setpoint.

## 7 Auxiliary supplies

An HLK-10M12 module makes isolated 12 V from the mains. It is connected before the NTCs, because the relay that shorts them needs 12 V to close. An MPE-12D15 makes ±15 V from the 12 V for the op-amps and the multiplier.

**Table 7.1:** Supply loading (datasheet maxima, partly estimated)

| Supply | Load | Capacity |
|---|---|---|
| +12 V | about 0.2 A (2.4 W) | 10 W |
| +15 V | about 22 mA | 34 mA |
| −15 V | about 17 mA | 34 mA |

## 8 Simulation

### 8.1 Model

The complete circuit was simulated in LTspice at the level of individual 50 kHz switching cycles, including the mains filter, the relay, the start-up logic and all protection circuits. The AD633, TL494, LM393 and TLP250H are behavioural models (they reproduce the function, limits and delays of the part). The MOSFET and diode are approximations fitted to datasheet values. Two cases were repeated with a detailed model of a TL072-type op-amp (ADTL084) and gave the same power factor to within 0.001. The runs behind Table 8.1 use the DC choke's real behaviour, with its inductance falling as current rises. The other runs use an ideal choke or, where stated, an earlier filter.

Four limits of the model should be kept in mind:

- **Efficiency is not a result.** Switching losses in the approximate models are not reliable; Table 4.1 is the loss estimate.
- Wiring inductance and noise pick-up on the perfboard are not modelled, so voltage spikes and noise may be worse on the bench.
- To save computing time, the steady-state and transient cases use shortened start-up timers. The plug-in and bring-up cases use the real ones.
- The circuit that arms the over-voltage latch was changed late in the design (last row of Table 8.4). The Table 8.1 cases, both sensing faults, the 220 V plug-in and the bring-up case were run with the final transistor-level circuit. The other cases represent it by an ideal switch with the first version's timing.

### 8.2 Steady state

![Figure 8.1: Simulated steady state at 220 V mains. Left: 360 W. Right: 100 W. Top: mains current with the voltage shape. Middle: inductor current and its reference. Bottom: output voltage.](figs/fig_steady.png)

Figure 8.1 shows the waveforms and Table 8.1 the results. PF includes the effect of the 50 kHz ripple; THD counts harmonics up to the 40th (2 kHz), the range the standard covers. The output ripple is sampled every 2 µs, which misses the shortest switching spikes; with every simulated point included it is 0.4–0.9 V higher.

**Table 8.1:** Simulated steady-state results, final design

| Input | Output | Power | PF | THD | Mains current (rms) | 50 kHz current in mains | Inductor peak | Output ripple (peak-to-peak) |
|---|---|---|---|---|---|---|---|---|
| 220 V | 360 V | 360 W | **0.994** | 3.22 % | 1.700 A | 0.117 A | 3.71 A | 8.71 V |
| 180 V | 380 V | 360 W | **0.996** | 2.33 % | 2.099 A | 0.141 A | 4.93 A | 7.23 V |
| 220 V | 360 V | 100 W | **0.968** | 7.89 % | 0.476 A | 0.060 A | 2.02 A | 3.17 V |
| 265 V | 380 V | 100 W | **0.943** | 12.36 % | 0.418 A | 0.066 A | 1.81 A | 2.95 V |

With 200 µH of mains inductance at 180 V, 380 V and 360 W, the PF is 0.997 and the THD 2.37 %. Four more points were run earlier with an ideal 100 µH choke, which changed PF by no more than 0.001 where both were compared (Table 8.2):

**Table 8.2:** Further steady-state points, simulated with an ideal choke

| Input | Output | Power | PF | THD |
|---|---|---|---|---|
| 220 V | 340 V | 360 W | 0.994 | 3.5 % |
| 245 V | 360 V | 360 W | 0.993 | 4.0 % |
| 260 V | 380 V | 360 W | 0.991 | 4.1 % |
| 220 V | 360 V | 50 W | 0.917 | 17.2 % |

**The light-load target is not met.** At 100 W, PF is below 0.98 at 220 V and 265 V, and THD is above 10 % at 265 V. The cause is the 50 Hz current of the filter capacitors, which does not shrink with the load; the control loops are not the cause.

![Figure 8.2: Simulated mains-current harmonics at 220 V, compared with the IEC 61000-3-2 Class A limits. The vertical scale is logarithmic; bars below 1 mA are not visible.](figs/fig_harmonics.png)

Even so, the harmonics are far below the standard's limits (Figure 8.2). The closest approach in Table 8.1 is the 33rd harmonic at 220 V and 360 W, at 12.9 % of its limit. With a 400 µH inductor the worst value is 22 %.

### 8.3 Start-up

![Figure 8.3: Simulated plug-in at 220 V with a 360 W load, using the real timers.](figs/fig_startup.png)

At 220 V with the full load connected, the output is within 1 % of 360 V **2.38 s** after plug-in and peaks at 364.8 V. The mains current peaks at 18.5 A. At 265 V, 380 V and 100 W, the output is within 1 % after 2.51 s, peaks at 381.5 V, and the mains current peaks at 22.2 A.

### 8.4 Load steps

![Figure 8.4: Simulated load steps. Left: 220 V mains. Right: 180 V mains, the worst case.](figs/fig_loadsteps.png)

**Table 8.3:** Simulated load steps

| Mains | Step | Result |
|---|---|---|
| 220 V | 100 → 360 W | Output dips to 337.7 V |
| 220 V | 360 → 100 W | Output rises to 381.9 V; the 388 V stop is not reached |
| 220 V | Load removed | Output rises to 369.5 V, then falls slowly |
| 180 V | 20 → 360 W | Output dips to 329.9 V, back within 1 % of 360 V after 0.15 s; inductor peak 5.18 A |

### 8.5 Faults and mains disturbances

![Figure 8.5: Simulated failure of the output-sense divider at 0.3 s. Left: the 388 V stop holds the output. Right: with that stop also disabled, the latch trips.](figs/fig_faults.png)

The most dangerous loop fault is an open output-sense wire: the voltage loop reads zero and asks for maximum power. In simulation the 388 V stop then holds the output, with a highest value of 388.7 V. With that stop disabled as well, a double fault, the latch ends switching at 394.0 V.

![Figure 8.6: Left: simulated brown-out. Right: simulated bring-up mode from a 72 V DC supply.](figs/fig_brownout_bringup.png)

When the mains falls from 220 V to 150 V, the converter stops after about 0.13 s. It restarts when the mains returns and is back within 1 % of 360 V about 0.2 s later. These times use the shortened timers; the real restart takes the full start-up sequence, roughly 2.4 s.

A short dropout is a harsher event for the diodes. An interruption of 45–85 ms does not trip the brown-out, so the relay stays closed and the returning mains recharges the capacitors directly. The simulated surge reaches 163 A with an $I^2t$ of 7.0 A²s with the first filter design, and 161 A and 6.6 A²s with the DC-side choke. That is about 4 % of what a 1N5408 with a 200 A surge rating can take, and about 1 % for the MB3510. A detector circuit was considered and left out, since it would turn every short flicker into a 2.4 s interruption.

### 8.6 What the simulations changed

**Table 8.4:** Design changes made because of simulation results

| Change | Problem found | Result |
|---|---|---|
| Mains sensing moved ahead of the NTCs | At 180 V and full load, the drop in the NTCs looked like a brown-out and the converter never started | Starts at 180 V with full load |
| Brown-out divider changed to 91 kΩ / 270 kΩ | The held voltage sagged 7.8 % between mains peaks and reset the start-up timer in every cycle | Sag 2.7 %; no false trips |
| Soft-start capacitor 10 µF → 3.3 µF | Setpoint not reached 4.5 s after plug-in | Within 1 % at 2.38 s |
| New mains filter (§4.5) | PF 0.979 at 360 W and 0.872 at 100 W (220 V) | PF 0.994 and 0.968 |
| Damper 0.47 µF + 22 Ω → 0.22 µF + 68 Ω | THD 14.7 % at 265 V, 100 W | THD 12.4 % |
| Latch-arming circuit revised (100 kΩ, 10 µF, extra diode) | A transistor-level test showed that the latch released itself after 84 ms | Holds until unplugged |

## 9 Hardware implementation

The design fills three 10 × 15 cm perfboards. The bridge, MOSFET and boost diode are mounted on a common heatsink, and the inductor sits on the boost board.

**Table 9.1:** The three boards

| Board | Parts | Contents | Highest voltage |
|---|---|---|---|
| Mains | 25 | Fuse, filter, 12 V supply, NTCs, relay, mains-shape sensing | Mains |
| Boost | 34 | DC choke, shunt, IRF840, diode, output capacitors, gate driver, sense dividers | 394 V DC |
| Control | 118 | References, loops, multiplier, PWM, protection | 15 V relative to the common ground |

One file, `board/netlist.py`, lists every part and connection. The schematics, layouts, parts lists and wire lists are generated from it or checked against it:

- the connections in the netlist match the simulated circuit;
- every schematic connection was rebuilt from the drawing and matches the netlist, for all 177 parts;
- each layout was checked for open circuits, short circuits, overlapping parts, and spacing between high- and low-voltage copper (two free holes).

The three boards need 1, 0 and 34 insulated wire jumpers. All grounds meet at one point, the ground end of the shunt, and the shunt voltage is carried by its own pair of wires, so that switching currents do not disturb the measurement. The schematics are in Appendix A and the layouts in Appendix B.

## 10 Components

**Table 10.1:** Reused and new parts

| Function | Reused from the previous prototypes | New in V2 |
|---|---|---|
| Power stage | IRF840, MUR1660CT, MB3510, 500 µH inductor, 2 × 1000 µF / 450 V | 0.1 Ω shunt, 1N5408, film capacitors, heatsink |
| Control | AD633, TL494, TLP250H | 2 × TL072, 0.1 % resistors, setpoint trimmer |
| Protection | – | 3 × LM393, 2 × TL431B, Zeners and small transistors |
| Mains entry | JQX-102F-P relay | Fuse, varistor, X2 / Y2 capacitors, common-mode choke, DC choke, NTCs |
| Supplies | MPE-12D15 | HLK-10M12 |

The reason for each part and value is in `DESIGN_RATIONALE.md`. Quantities, sizes and sources are in separate parts lists (`BOM_V2.md`, `BOM_V2_NEW.md`), which are kept with the build files and not in the public repository. Three choices should not be changed casually:

- **0.1 % resistors and TL431B** keep the over-voltage latch below 400 V.
- **The 1N5408 must have a stated 200 A surge rating**, because of the dropout surge in §8.5.
- **X2 and Y2 capacitors** are safety-rated types. Ordinary capacitors are not acceptable in those positions.

## 11 Build and test plan

A jumper lowers the setpoint to about 151 V, and a second one holds the brown-out circuit on. The whole converter can then run from two 36 V bench supplies in series (72 V DC). In simulation it settles at 150.7 V, within 1 % of the setpoint 2.64 s after switch-on. Together with bench tests of the control board on 12 V, this allows both loops and the protection thresholds to be checked before mains is connected.

**Table 11.1:** Test stages. Each must pass before the next begins

| Stage | Supply | What is checked |
|---|---|---|
| Parts | – | Inductor saturation (≥ 6.0 A) and resistance (≤ 0.15 Ω), transistor pinouts, capacitor and module sizes |
| Power-off checks | – | No short circuits; correct resistances; insulation of the heatsink |
| A: control board | 12 V | References, oscillator, start-up timer, all protection thresholds |
| B: gate drive | 12 V | Gate waveform; each protection stops the pulses |
| C: low-voltage run | 72 V DC | Both loops, 151 V output, calibration of the 388 V and 394 V trips |
| D: first mains run | 220 V AC | Start-up sequence and 360 V output at about 130 W |
| E: full power | 220 V AC | 360 W, ripple, power factor, temperature, load steps |

The step-by-step procedure with expected readings is a separate document (`BRINGUP_V2.md`), also kept with the build files. Its main safety rules are:

- Use a mains socket with a residual-current device and a working earth.
- Once mains is connected, use only high-voltage differential probes. An ordinary probe's ground clip would short the circuit to earth.
- After unplugging, measure the output and discharge it before touching anything. The capacitors hold about 36 J at 380 V.
- Never work alone on stages C to E.

## 12 Comparison with the previous version

**Table 12.1:** Previous prototype and V2. *Measured* and *simulated* results are not directly comparable

| | Previous prototype [1] | V2 |
|---|---|---|
| Status | Built and measured | Designed and simulated, not built |
| Mains connection | Isolation transformer and autotransformer | Direct |
| Highest input voltage | 62.31 V rms (measured) | 265 V rms (simulated) |
| Output | 64.31 V and 120.69 V, set by hand | 340–380 V, regulated |
| Highest power | 14.36 W (measured) | 360 W (simulated) |
| Current THD | 10 % and 6.2 % (measured) | 3.2 % at 360 W, 7.9 % at 100 W (simulated, 220 V) |
| Power factor | Not measured; at least 0.83–0.87 | 0.994 at 360 W, 0.968 at 100 W (simulated, 220 V) |
| Voltage loop in hardware | Removed | Included |
| Protection | None described | Six functions, independent of the loops |
| Inductor | 20 mH (report); a 500 µH version was also made | 500 µH |

A fairer comparison is between the two *simulations*. The previous design's simulated THD was below 2 %, lower than V2's 3.2 % at 360 W. It used an inductor 40 times larger, which has far less ripple, and it had no mains filter, whose capacitors add to the distortion. V2 gives up a little on this figure in exchange for a much smaller inductor and a direct mains connection.

## 13 Limitations, conclusions and future work

### 13.1 Limitations

- **Nothing has been measured.** The previous project showed how far hardware can differ from simulation.
- The 500 µH inductor has not been tested for saturation. The design depends on it.
- PF and THD targets are missed at 100 W (§8.2).
- Peak current during faults exceeds the 5.99 A threshold (§6.2).
- Compliance with conducted-emission limits is unknown, and the filter has only been simulated.
- The output is **not isolated** from the mains. A charger needs an isolated DC–DC stage after this one.
- The loss and temperature figures rest on assumptions that should be replaced by measurements.

### 13.2 Conclusions

The previous project proved the analog current loop at low voltage. V2 turns it into a complete converter design that connects directly to the mains, regulates its output and protects itself. The multiplier now works with volts instead of millivolts, one common ground removes the isolation problem, and the over-voltage protection does not rely on the circuits it guards.

Simulation of the full switching circuit gives a power factor of 0.994 at 220 V and 360 W, harmonics no higher than 12.9 % of the Class A limits, and an output that stays below 400 V in the simulated faults. It also exposed several design errors, among them a start-up deadlock and a latch that released itself, and these were corrected before any hardware was built. The next step is to build the boards and repeat these tests on the bench.

### 13.3 Future work

1. Test the inductor, build the boards, and complete stages A to E.
2. Measure power factor, THD and efficiency across the input and load range, and compare them with Chapter 8.
3. Improve light-load power factor, for example with smaller filter capacitors, checked against measured emissions.
4. Move from perfboard to a printed circuit board to reduce wiring inductance and noise.
5. Add the isolated DC–DC stage to complete the on-board charger.

## Data and code availability

The repository that contains this report also holds the simulated netlists of all 44 cases, the scripts that generated and evaluated them, the results as tables (`sim/results/*.csv`), the reduced waveform data behind the figures, and the calculation scripts for Chapters 4 to 6. The raw waveforms (about 14 GB) are not included; `sim/run.py` recreates them with LTspice, one case at a time.

## References

1. M. Tiwari and K. Bharath Varma, "Analog-Controlled Boost PFC Converter for EV Charging Applications," B.Tech. project report, supervised by B. Prathap Reddy, Department of Electrical Engineering, Indian Institute of Technology Indore, November 2026.
2. P. C. Todd, "UC3854 Controlled Power Factor Correction Circuit Design," Unitrode Application Note U-134, Texas Instruments SLUA144. <https://www.ti.com/lit/pdf/slua144>
3. L. H. Dixon, "Average Current Mode Control of Switching Power Supplies," Unitrode Application Note U-140, Texas Instruments SLUA079. <https://www.ti.com/lit/an/slua079/slua079.pdf>
4. R. D. Middlebrook, "Input Filter Considerations in Design and Application of Switching Regulators," *IEEE Industry Applications Society Annual Meeting*, 1976, pp. 366–382.
5. O. García, J. A. Cobos, R. Prieto, P. Alou and J. Uceda, "Single Phase Power Factor Correction: A Survey," *IEEE Transactions on Power Electronics*, vol. 18, no. 3, pp. 749–755, 2003. <https://doi.org/10.1109/TPEL.2003.810856>
6. IEC 61000-3-2:2018 with amendments 1 (2020) and 2 (2024), *Limits for harmonic current emissions (equipment input current ≤ 16 A per phase)*. <https://webstore.iec.ch/publication/92799>. The Class A values used here were taken from a secondary source and should be checked against the standard before any compliance claim.
7. Texas Instruments, *TL494 Pulse-Width-Modulation Control Circuits*, datasheet SLVS074J.
8. Texas Instruments, *TL431 Precision Programmable Reference*, datasheet SLVS543.
9. Analog Devices, *AD633 Low Cost Analog Multiplier*, datasheet Rev. K.
10. Texas Instruments, *TL07xx FET-Input Operational Amplifiers*, datasheet SLOS080W.
11. Toshiba, *TLP250H* gate-driver photocoupler, datasheet.
12. Vishay, *IRF840 Power MOSFET*, document 91070.
13. onsemi, *MUR1620CT / MUR1660CT Ultrafast Rectifiers*, datasheet MUR1620CT/D, Rev. 9.
14. Würth Elektronik, *7447070* (WE-FI) and *744824101* (WE-CMBNC), datasheets.

## Appendix A: Schematics

Generated from the board netlist. Blue labels name a connection: points with the same label are joined, also across sheets.

![Figure A.1: Mains board (sheet M1)](../schematic/SCH_M1_mains_board.png)

![Figure A.2: Boost board (sheet P1)](../schematic/SCH_P1_boost_board.png)

![Figure A.3: Control board, supplies and references (sheet C1)](../schematic/SCH_C1_supply_refs.png)

![Figure A.4: Control board, voltage loop, multiplier and current loop (sheet C2)](../schematic/SCH_C2_loops_multiplier.png)

![Figure A.5: Control board, over-voltage and current limit (sheet C3)](../schematic/SCH_C3_ovp_latch.png)

![Figure A.6: Control board, brown-out, 12 V monitor and start-up timer (sheet C4)](../schematic/SCH_C4_brownout_uv_go.png)

![Figure A.7: Control board, PWM and gate-drive enable (sheet C5)](../schematic/SCH_C5_pwm_drive.png)

## Appendix B: Board layouts

Component side: place the parts from this view. Solder side: mirrored, as seen with the board turned over.

![Figure B.1: Mains board, component side](../board/mains_layout_top.png)

![Figure B.2: Mains board, solder side](../board/mains_layout_bottom.png)

![Figure B.3: Boost board, component side](../board/boost_layout_top.png)

![Figure B.4: Boost board, solder side](../board/boost_layout_bottom.png)

![Figure B.5: Control board, component side](../board/control_layout_top.png)

![Figure B.6: Control board, solder side](../board/control_layout_bottom.png)

## Appendix C: Main design values

| Group | Item | Value |
|---|---|---|
| Power stage | Boost inductor L2 | 500 µH |
| Power stage | Output capacitance C1, C2 | 2 × 1000 µF in series (500 µF) |
| Power stage | Balancing resistors RBAL1, RBAL2 | 100 kΩ, 2 W each |
| Power stage | Shunt RSH | 0.1 Ω, 3 W |
| Power stage | Gate resistor RG; gate pull-down RGS; gate clamp DZG | 10 Ω; 10 kΩ; 15 V |
| Filter | CX1; CY1, CY2 | 0.1 µF X2; 2.2 nF Y2 each |
| Filter | Common-mode choke L1 | 1 mH, 10 A |
| Filter | DC choke LDC; resistor across it RPDC | 100 µH, 6 A; 100 Ω, 1 W |
| Filter | CBUS; damper CDB + RDB | 1 µF; 0.22 µF + 68 Ω |
| Plug-in | NTC1, NTC2 | 2 × 5 Ω in series |
| Plug-in | Fuse F1; varistor RV1 | T4A; 14D471K |
| Output sensing | RT1–RT3; RB0 + RB3 + VR1 | 3 × 470 kΩ; 9.1 kΩ + 220 Ω + 1 kΩ trimmer |
| Mains shape | RS1–RS3; RSB; CSB | 3 × 390 kΩ; 18 kΩ; 2.2 nF |
| Voltage loop | RZ + CZ; CPV | 220 kΩ + 330 nF; 27 nF |
| Voltage loop | Clamp DZ1, DZ2 | 6.8 V, 2.4 V |
| Voltage loop | Soft start RSS, CSS | 100 kΩ, 3.3 µF |
| Current loop | RMO; RCI | 22 kΩ; 2.2 kΩ |
| Current loop | RF + CFZ; CFP | 3.3 kΩ + 8.2 nF; 1.8 nF |
| PWM | RT, CT | 9.1 kΩ, 2.2 nF (50.0 kHz) |
| Over-voltage | RO1–RO3; RX; RY1 + RY2 | 3 × 470 kΩ; 196 Ω; 8.87 kΩ + 118 Ω |
| Over-voltage | Hysteresis RDH1, RDH2 | 4.7 kΩ, 750 kΩ |
| Over-voltage | Latch arming RLEN, CLEN, DZL | 100 kΩ, 10 µF, 8.2 V |
| Current limit | ROC1, ROC2; COC | 2.4 kΩ, 10 kΩ; 100 pF |
| Brown-out | RBO1, RBO2; RBOH; CHOLD | 91 kΩ, 270 kΩ; 2.2 MΩ; 1 µF |
| 12 V monitor | RUV1, RUV2 | 33 kΩ, 10 kΩ |
| Start-up timer | RTM, CTM | 1 MΩ, 4.7 µF |
| Bring-up mode | RJ1, RJ2 (with jumper JP1) | 2 × 499 kΩ (setpoint about 151 V) |
