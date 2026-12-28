"""
Schematic, one sheet per functional block, drawn with schemdraw FROM netlist.py and CHECKED against it.

Every part is placed between explicit points; its pin numbers and value come from netlist.py. After drawing, the
checker rebuilds the connectivity from the geometry (wire ends, pins, net labels; a pin or wire end lying on a wire
joins it) and requires:
  - every drawn node carries exactly one netlist net (no short between nets on the drawing),
  - a net that appears as more than one node (on one sheet or several) carries a net label at each node,
  - every pin of every part in netlist.py is drawn exactly once over all sheets.
Run: python schematic.py   ->  ../schematic/SCH_*.png + .svg, exit code 0 = drawings match netlist.py
"""
import math, pathlib, sys
import schemdraw
import schemdraw.elements as e
from netlist import PARTS, PART

OUT = pathlib.Path(__file__).parent.parent / "schematic"
OUT.mkdir(exist_ok=True)
PIN_ORDER = {"R": (1, 2), "R2W": (1, 2), "R3W": (1, 2), "NTC": (1, 2), "CC": (1, 2), "CF": (1, 2), "CX": (1, 2),
             "CY": (1, 2), "CFB": (1, 2), "CFS": (1, 2), "CF630": (1, 2), "CE": ("+", "-"), "CBIG": ("+", "-"),
             "D": ("A", "K"), "DZ": ("A", "K"), "FUSE": (1, 2), "MOV": (1, 2), "JMP": (1, 2), "LCHOKE": (1, 2)}
SHOW = {"p12": "+12 V", "p15": "+15 V", "n15": "-15 V", "p5": "+5 V (TL494 REF)", "GND": "GND"}
LBLC = "#1050b0"


def short(v):
    v = v.replace(" multi-turn", "").replace(" low-leakage", " low-leak")
    for cut in (" screw terminal", " time-lag", " + PCB", " (", " film", " varistor"):
        if cut in v:
            v = v.split(cut)[0]
    return v


class Sheet:
    def __init__(self, key, title, note=""):
        self.key, self.title, self.note = key, title, note
        self.d = schemdraw.Drawing(show=False)
        self.d.config(fontsize=9, lw=1.1, margin=2.5)
        self.pins, self.segs, self.labels = [], [], []

    # ---------- registration ----------
    def _pin(self, ref, pin, pt):
        assert ref in PART, ref
        assert pin in PART[ref][3], f"{ref} has no pin {pin} in netlist.py"
        self.pins.append((ref, pin, (round(pt[0], 3), round(pt[1], 3))))

    # ---------- parts ----------
    def two(self, ref, p, q, flip=False, side=None, label=None):
        """two-terminal part from p to q; first netlist pin at p (second if flip). side: r / l (vertical), t / b."""
        kind, val = PART[ref][1], PART[ref][2]
        if kind in ("R", "R2W", "R3W"):
            el = e.Resistor()
        elif kind == "NTC":
            el = e.Thermistor()
        elif kind == "MOV":
            el = e.RBox()
        elif kind in ("CE", "CBIG"):
            el = e.Capacitor(polar=True)
        elif kind == "D":
            el = e.Schottky() if "BAT" in val else e.Diode()
        elif kind == "DZ":
            el = e.Zener()
        elif kind == "FUSE":
            el = e.Fuse()
        elif kind == "JMP":
            el = e.Switch()
        elif kind == "LCHOKE":
            el = e.Inductor2(loops=3)
        else:
            el = e.Capacitor()
        a, b = PIN_ORDER[kind]
        if flip:
            a, b = b, a
        self.d.add(el.endpoints(p, q))
        txt = label if label is not None else f"{ref}\n{short(val)}"
        mx, my = (p[0] + q[0]) / 2, (p[1] + q[1]) / 2
        vert = abs(p[0] - q[0]) < abs(p[1] - q[1])
        side = side or ("r" if vert else "t")
        pos, ha, va = {"r": ((mx + 0.45, my), "left", "center"), "l": ((mx - 0.45, my), "right", "center"),
                       "t": ((mx, my + 0.5), "center", "bottom"), "b": ((mx, my - 0.5), "center", "top")}[side]
        self.d.add(e.Label().at(pos).label(txt, fontsize=8, halign=ha, valign=va))
        self._pin(ref, a, p)
        self._pin(ref, b, q)
        return el

    def el(self, ref, element, pinmap, label=None, lpos=None, ha="left"):
        """any element; pinmap {netlist pin: anchor name}; returns absolute anchors"""
        el = self.d.add(element)
        A = {k: (v.x, v.y) for k, v in el.absanchors.items()}
        for p, an in pinmap.items():
            self._pin(ref, p, A[an])
        if lpos is not None:
            self.d.add(e.Label().at(lpos).label(label or f"{ref}\n{short(PART[ref][2])}", fontsize=8, halign=ha,
                                                valign="center"))
        return A

    def stub(self, p, net, dirn, n=1.2, text=None):
        """short wire from pin p in direction dirn (l/r/u/d) ending in a net label / supply symbol"""
        dx, dy = {"l": (-n, 0), "r": (n, 0), "u": (0, n), "d": (0, -n)}[dirn]
        q = (p[0] + dx, p[1] + dy)
        self.w(p, q)
        loc = {"l": "left", "r": "right", "u": "up", "d": "down"}[dirn]
        if net == "GND" and dirn != "d":
            r = (q[0], q[1]) if dirn in ("l", "r") else q
            self.lab("GND", r)
        else:
            self.lab(net, q, loc, text)
        return q

    def tp(self, ref, p, loc="right"):
        self.d.add(e.Dot(open=True, radius=0.15).at(p).label(f"{ref}\n{PART[ref][4]}", loc=loc, fontsize=7.5))
        self._pin(ref, 1, p)

    def ic(self, ref, at, pins, w=None, size=None, label=None, lloc="center"):
        """pins: list of (pin, name, side); per side listed bottom-to-top (left/right) or left-to-right (top/bottom).
        returns {pin: (x, y)}"""
        ip = [e.IcPin(name=n, pin=str(p), side=s, anchorname=f"p{p}") for p, n, s in pins]
        kw = {"edgepadH": 0.8, "edgepadW": 0.8}
        if size:
            kw["size"] = size
        el = self.d.add(e.Ic(pins=ip, **kw).right().at(at).label(label or f"{ref}\n{short(PART[ref][2])}", lloc,
                                                                   fontsize=10, color="#333333"))
        out = {}
        for p, n, s in pins:
            pt = el.absanchors[f"p{p}"]
            out[p] = (pt.x, pt.y)
            if p in PART[ref][3]:
                self._pin(ref, p, out[p])
        return out

    def opamp(self, ref, unit, at, power=False, flip=False, label=True):
        """at = position of the (-) input. unit 'A' pins 1 out / 2 - / 3 +, unit 'B' 7 / 6 / 5. power: 8 = vd, 4 = vs."""
        el = e.Opamp(leads=True).right().at(at).anchor("in1")
        if flip:
            el = el.flip()
        if label:
            el = el.label(f"{ref}{unit} {PART[ref][2]}", "center", fontsize=7.5, ofst=(0.9, 1.25 if not flip else -1.25))
        el = self.d.add(el)
        m = {"A": {"out": 1, "in1": 2, "in2": 3}, "B": {"out": 7, "in1": 6, "in2": 5}}[unit]
        if power:
            m.update({"vd": 8, "vs": 4})
        A = {k: (v.x, v.y) for k, v in el.absanchors.items()}
        for an, p in m.items():
            self._pin(ref, p, A[an])
        return A

    def bjt(self, ref, base_at, rev=False, flip=False, side=None):
        """rev: base on the right; flip: emitter on top (NPN) / collector on top (PNP)"""
        val = PART[ref][2]
        el = (e.BjtPnp() if val in ("BC557",) else e.BjtNpn()).right()
        if rev:
            el = el.reverse()
        if flip:
            el = el.flip()
        el = self.d.add(el.at(base_at).anchor("base"))
        A = {k: (v.x, v.y) for k, v in el.absanchors.items()}
        side = side or ("l" if rev else "r")
        cx = A["collector"][0] + (0.45 if side == "r" else -0.45)
        self.d.add(e.Label().at((cx, base_at[1])).label(f"{ref}\n{val}", fontsize=8,
                                                          halign="left" if side == "r" else "right", valign="center"))
        for an, p in (("collector", "C"), ("base", "B"), ("emitter", "E")):
            self._pin(ref, p, A[an])
        return A

    # ---------- wiring ----------
    def w(self, *pts):
        for a, b in zip(pts, pts[1:]):
            self.d.add(e.Line().endpoints(a, b))
            self.segs.append(((round(a[0], 3), round(a[1], 3)), (round(b[0], 3), round(b[1], 3))))

    def hv(self, a, b):                  # horizontal first, then vertical
        self.w(a, (b[0], a[1]), b)

    def vh(self, a, b):                  # vertical first, then horizontal
        self.w(a, (a[0], b[1]), b)

    def dot(self, p):
        self.d.add(e.Dot(radius=0.09).at(p))

    def lab(self, net, p, loc="right", text=None):
        """net label (connects by name to every other label of the same net, on any sheet)"""
        if net == "GND":
            self.d.add(e.Ground(lead=False).at(p))
        elif net in ("p12", "p15", "p5") and loc == "up":
            self.d.add(e.Vdd(lead=False).at(p).label(SHOW[net], fontsize=8))
        elif net == "n15" and loc == "down":
            self.d.add(e.Vss(lead=False).at(p).label(SHOW[net], fontsize=8, loc="bottom"))
        else:
            hal = {"right": "left", "left": "right", "up": "center", "down": "center"}[loc]
            dx, dy = {"right": (0.15, 0), "left": (-0.15, 0), "up": (0, 0.3), "down": (0, -0.35)}[loc]
            self.d.add(e.Dot(radius=0.07, open=True).at(p))
            self.d.add(e.Label().at((p[0] + dx, p[1] + dy)).label(text or SHOW.get(net, net), color=LBLC, fontsize=8.5,
                                                                    halign=hal, valign="center"))
        self.labels.append((net, (round(p[0], 3), round(p[1], 3))))

    def text(self, p, s, size=8, color="#444444", halign="left"):
        self.d.add(e.Label().at(p).label(s, fontsize=size, color=color, halign=halign, valign="top"))

    # ---------- output ----------
    def save(self):
        b = self.d.get_bbox()
        self.text((b.xmin, b.ymax + 2.2), self.title, size=12, color="#111111")
        if self.note:
            self.text((b.xmin, b.ymax + 1.2), self.note, size=8)
        self.d.save(str(OUT / f"SCH_{self.key}.svg"))
        self.d.save(str(OUT / f"SCH_{self.key}.png"), dpi=140)


# ================================== checker ==================================
def on_seg(p, a, b, tol=1e-3):
    (px, py), (ax, ay), (bx, by) = p, a, b
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    if L2 == 0:
        return abs(px - ax) < tol and abs(py - ay) < tol
    t = ((px - ax) * dx + (py - ay) * dy) / L2
    if t < -1e-6 or t > 1 + 1e-6:
        return False
    cx, cy = ax + t * dx, ay + t * dy
    return math.hypot(px - cx, py - cy) < tol


def check(sheets):
    errs = []
    drawn = {}
    net_nodes = {}                                   # net -> list of (sheet, node, labelled?)
    for S in sheets:
        par = {}
        def f(x):
            par.setdefault(x, x)
            while par[x] != x:
                par[x] = par[par[x]]
                x = par[x]
            return x
        def u(a, b):
            par[f(a)] = f(b)
        pts = [p for _, _, p in S.pins] + [p for _, p in S.labels] + [p for s in S.segs for p in s]
        for p in pts:
            f(p)
        for a, b in S.segs:
            u(a, b)
        for p in set(pts):
            for a, b in S.segs:
                if on_seg(p, a, b):
                    u(p, a)
        nodes = {}
        for ref, pin, p in S.pins:
            nodes.setdefault(f(p), {"pins": [], "labels": set()})["pins"].append((ref, pin))
            key = (ref, pin)
            if key in drawn:
                errs.append(f"{ref}.{pin} drawn twice ({drawn[key]} and {S.key})")
            drawn[key] = S.key
        for net, p in S.labels:
            nodes.setdefault(f(p), {"pins": [], "labels": set()})["labels"].add(net)
        for nid, nd in nodes.items():
            nets = {PART[r][3][p] for r, p in nd["pins"]} | nd["labels"]
            if len(nets) > 1:
                errs.append(f"[{S.key}] SHORT on drawing: {sorted(nets)} via {nd['pins']}")
            for n in nets:
                net_nodes.setdefault(n, []).append((S.key, nid, n in nd["labels"], nd["pins"]))
    for n, lst in net_nodes.items():
        if len(lst) > 1:
            for sk, nid, lab, pins in lst:
                if not lab:
                    errs.append(f"[{sk}] net {n} is split on the drawings and this piece has no label: {pins}")
    for ref, kind, val, pins, note, b in PARTS:
        for p in pins:
            if (ref, p) not in drawn:
                errs.append(f"{ref}.{p} ({pins[p]}) is not drawn")
    return errs


# ================================== sheets ==================================
def sheet_ovp():
    S = Sheet("C3_ovp_latch", "CONTROL BOARD - sheet C3: over-voltage stop 388 V, over-voltage latch 394 V, current limit 5.99 A",
              "U4A stops the PWM above 388 V and lets it restart at 383.1 V.  U4B latches above 394 V once QL is armed "
              "(~1.35 s after power-up: RLEN / CLEN / DZL / DLEN); unplug to reset.  U5A: cycle-by-cycle current limit.")
    # ---- OVP divider bottom: ovpa - RX - ovpb - RY1 - ry - RY2 - GND
    S.lab("ovpa", (0, 20), "left", "ovpa (JCP2-2; 3 x 470k on the boost board)")
    S.w((0, 20), (8, 20)); S.dot((3, 20))
    S.two("RX", (3, 20), (3, 16), side="l")
    S.two("RY1", (3, 16), (3, 12), side="l")
    S.two("RY2", (3, 12), (3, 8), side="l")
    S.lab("GND", (3, 8))
    # ---- U4A dynamic stop: - = ovpa, + = dyp, out = FAULT_N
    A = S.opamp("U4", "A", (8, 20), power=True)
    S.w(A["vd"], (A["vd"][0], 21.2)); S.lab("p12", (A["vd"][0], 21.2), "up")
    S.w(A["vs"], (A["vs"][0], 17.9)); S.lab("GND", (A["vs"][0], 17.9))
    S.w(A["in2"], (6, A["in2"][1]))
    y2 = A["in2"][1]
    S.two("RDH1", (6, y2 - 4), (6, y2), side="l")
    S.lab("ref2", (6, y2 - 4), "down", "ref2 (2.495 V)")
    S.w(A["out"], (14, A["out"][1])); S.dot((14, A["out"][1]))
    S.w((14, A["out"][1]), (14, 16.5))
    S.two("RDH2", (14, 16.5), (7.4, 16.5), side="b")
    S.w((7.4, 16.5), (7.4, y2)); S.dot((7.4, y2))
    S.w((14, A["out"][1]), (15.5, A["out"][1])); S.lab("fault_n", (15.5, A["out"][1]), "right", "FAULT_N")
    # ---- U4B latch: - = ovpb, + = latp, out = LATCH
    S.dot((3, 16)); S.w((3, 16), (4.5, 16), (4.5, 11), (8, 11))
    B = S.opamp("U4", "B", (8, 11))
    yl = B["in2"][1]
    S.w(B["in2"], (5, yl))
    S.two("RLP", (5, yl - 4), (5, yl), side="l")
    S.lab("ref2", (5, yl - 4), "down", "ref2")
    yo = B["out"][1]
    S.w(B["out"], (21, yo))
    S.two("RLPU", (13, 14), (13, yo), side="r"); S.lab("p12", (13, 14), "up"); S.dot((13, yo))
    Q = S.bjt("QL", (17, 7), rev=True, flip=True)
    S.w(Q["emitter"], (Q["emitter"][0], yo)); S.dot((Q["emitter"][0], yo))
    S.w(Q["collector"], (Q["collector"][0], 1.5), (12, 1.5))
    S.two("DLAT", (7.5, 1.5), (12, 1.5), side="b")
    S.w((7.5, 1.5), (7.5, yl)); S.dot((7.5, yl))
    S.w(Q["base"], (18.5, 7)); S.dot((18.5, 7))
    S.two("RQL2", (18.5, 7), (18.5, yo), side="r"); S.dot((18.5, yo))
    S.two("RQL", (21.5, 7), (18.5, 7), side="b")
    S.two("DZL", (21.5, 7), (24.5, 7), side="b")
    S.two("DLEN", (27.5, 7), (24.5, 7), side="b")
    S.w((27.5, 7), (29.5, 7)); S.dot((29.5, 7))
    S.two("RLEN", (29.5, 11), (29.5, 7), side="r"); S.lab("p12", (29.5, 11), "up")
    S.two("CLEN", (29.5, 7), (29.5, 3), side="r"); S.lab("GND", (29.5, 3))
    S.two("DLL", (25, yo), (21, yo), side="b"); S.lab("led_en", (25, yo), "right", "LED_EN")
    S.dot((21, yo)); S.w((21, yo), (21, 12.5))
    S.two("DLF", (25, 12.5), (21, 12.5), side="t"); S.lab("fault_n", (25, 12.5), "right", "FAULT_N")
    S.text((19.2, 5.6), "arming: LEN charges via RLEN;\nQL conducts once LEN > ~9 V", size=7)
    # ---- U5A cycle-by-cycle current limit: - = GND, + = nocp, out = FAULT_N
    C = S.opamp("U5", "A", (11, -3), power=True)
    S.w(C["in1"], (10.2, -3)); S.lab("GND", (10.2, -3))
    S.w(C["vd"], (C["vd"][0], -1.8)); S.lab("p12", (C["vd"][0], -1.8), "up")
    S.w(C["vs"], (C["vs"][0], -5.2)); S.lab("GND", (C["vs"][0], -5.2))
    yn = C["in2"][1]
    S.w((5, yn), C["in2"])
    S.lab("bneg", (1, yn), "left", "bneg (JCP2-3, shunt -)")
    S.two("ROC1", (1, yn), (5, yn), side="b")
    S.two("ROC2", (5, yn + 4), (5, yn), side="l"); S.lab("ref2", (5, yn + 4), "up", "ref2"); S.dot((5, yn))
    S.two("COC", (6.5, yn), (6.5, yn - 3), side="r"); S.lab("GND", (6.5, yn - 3)); S.dot((6.5, yn))
    S.two("DOC", (9.5, yn - 3), (9.5, yn), side="r"); S.lab("GND", (9.5, yn - 3)); S.dot((9.5, yn))
    S.w(C["out"], (16, C["out"][1])); S.lab("fault_n", (16, C["out"][1]), "right", "FAULT_N")
    return S


def sheet_bo_go():
    S = Sheet("C4_brownout_uv_go", "CONTROL BOARD - sheet C4: brown-out, 12 V under-voltage, GO timer, LED_EN",
              "U9A + DPK + CHOLD hold the mains-shape peak; U5B stops below 151 Vrms, restarts above 161 Vrms.  U6A: 12 V below "
              "10.73 V.  U6B: GO goes high ~1.1 s after mains and 12 V are OK.  Any fault pulls LED_EN low (gate driver off).")
    # ---- precision peak detector U9A: + = vsin, - = hold, out = pk
    A = S.opamp("U9", "A", (4, 20), power=True)
    yo = A["out"][1]
    S.w(A["vd"], (A["vd"][0], 21.2)); S.lab("p15", (A["vd"][0], 21.2), "up")
    S.w(A["vs"], (A["vs"][0], 17.9)); S.lab("n15", (A["vs"][0], 17.9), "down")
    S.w(A["in2"], (1.5, A["in2"][1])); S.lab("vsin", (1.5, A["in2"][1]), "left", "vsin (mains shape)")
    S.two("DPK", A["out"], (10.5, A["out"][1]), side="t")
    S.w((10.5, A["out"][1]), (13.5, A["out"][1]))
    S.dot((11.5, A["out"][1])); S.w((11.5, A["out"][1]), (11.5, 23.5), (3, 23.5), (3, 20), A["in1"])
    S.dot((12.5, A["out"][1])); S.two("CHOLD", (12.5, yo), (12.5, yo - 3.5), side="r"); S.lab("GND", (12.5, yo - 3.5))
    S.two("RBO1", (13.5, yo), (16.5, yo), side="t")
    # ---- brown-out comparator U5B: - = ref2, + = bop, out = bo
    S.w((16.5, yo), (23, yo))
    S.dot((17.5, yo)); S.two("RBO2", (17.5, yo), (17.5, yo - 3.5), side="l"); S.lab("GND", (17.5, yo - 3.5))
    S.dot((19.5, yo)); S.two("JP2", (19.5, yo - 3), (19.5, yo), side="r")
    S.two("RJP2", (19.5, yo - 6.5), (19.5, yo - 3), side="r"); S.lab("p5", (19.5, yo - 6.5), "down", "+5 V")
    S.text((20.3, yo - 6.2), "JP2: fit only for the\n72 V DC bring-up", size=7)
    B = S.opamp("U5", "B", (23, yo + 1.25))
    S.w(B["in1"], (22.05, B["in1"][1])); S.lab("ref2", (22.05, B["in1"][1]), "left", "ref2")
    yb = B["out"][1]
    S.w(B["out"], (31, yb))
    S.dot((28, yb)); S.w((28, yb), (28, 22.5))
    S.two("RBOH", (28, 22.5), (20.5, 22.5), side="t"); S.w((20.5, 22.5), (20.5, yo)); S.dot((20.5, yo))
    S.dot((29.5, yb)); S.two("RBOPU", (29.5, yb - 3.5), (29.5, yb), side="l"); S.lab("p5", (29.5, yb - 3.5), "down", "+5 V")
    S.two("DBT", (31, yb - 3.5), (31, yb), side="r"); S.lab("tmr", (31, yb - 3.5), "down", "tmr (GO timer)")
    S.text((31.4, yb + 0.9), "bo: low = brown-out", size=7)
    # ---- U9B unused: follower with + at GND
    U = S.opamp("U9", "B", (4, 13.5))
    S.w(U["out"], (8.2, U["out"][1]), (8.2, 14.6), (3.4, 14.6), (3.4, 13.5), U["in1"])
    S.w(U["in2"], (3.0, U["in2"][1])); S.lab("GND", (3.0, U["in2"][1]))
    S.text((9, 13.6), "U9B unused (follower, + to GND)", size=7)
    # ---- 12 V under-voltage U6A: - = ref2, + = uvp, out = uv
    C = S.opamp("U6", "A", (6, 7.25), power=True)
    S.w(C["vd"], (C["vd"][0], 8.6)); S.lab("p12", (C["vd"][0], 8.6), "up")
    S.w(C["vs"], (C["vs"][0], 5.0)); S.lab("GND", (C["vs"][0], 5.0))
    S.w(C["in1"], (5.0, C["in1"][1])); S.lab("ref2", (5.0, C["in1"][1]), "left", "ref2")
    S.w(C["in2"], (3, C["in2"][1])); y6 = C["in2"][1]
    S.two("RUV1", (3, y6 + 3.5), (3, y6), side="l"); S.lab("p12", (3, y6 + 3.5), "up"); S.dot((3, y6))
    S.two("RUV2", (3, y6), (3, y6 - 3.5), side="l"); S.lab("GND", (3, y6 - 3.5))
    yu = C["out"][1]
    S.w(C["out"], (15, yu))
    S.dot((11, yu)); S.two("RUVPU", (11, yu + 3.5), (11, yu), side="r"); S.lab("p12", (11, yu + 3.5), "up")
    S.dot((13, yu)); S.two("DUT", (13, 3), (13, yu), side="l")
    S.two("DUL", (15, 3), (15, yu), side="r"); S.lab("led_en", (15, 3), "down", "LED_EN")
    S.text((9.6, yu + 0.9), "uv", size=7)
    # ---- GO timer U6B: - = ref2, + = tmr, out = GO
    D = S.opamp("U6", "B", (21, 7.25))
    S.w(D["in1"], (20.3, D["in1"][1]), (20.3, 8.6)); S.lab("ref2", (20.3, 8.6), "up", "ref2")
    yt = D["in2"][1]
    S.w((18, yt), D["in2"])
    S.w((13, 3), (13, 1.5), (18, 1.5), (18, yt)); S.dot((18, 1.5)); S.lab("tmr", (18, 1.5), "right", "tmr")
    S.dot((18, yt)); S.two("RTM", (18, yt + 3.5), (18, yt), side="l"); S.lab("p12", (18, yt + 3.5), "up")
    S.dot((19.3, yt)); S.two("CTM", (19.3, yt), (19.3, yt - 3), side="r"); S.lab("GND", (19.3, yt - 3))
    yg = D["out"][1]
    S.w(D["out"], (32, yg))
    S.dot((26, yg)); S.two("RGO", (26, yg + 3.5), (26, yg), side="r"); S.lab("p12", (26, yg + 3.5), "up")
    S.dot((28, yg)); S.two("DLG", (28, 3), (28, yg), side="r"); S.lab("led_en", (28, 3), "down", "LED_EN")
    S.tp("TP8", (30, yg), loc="top")
    S.lab("go", (32, yg), "right", "GO (JCM-3 -> relay; soft-start reset)")
    # ---- LED_EN pull-up
    S.two("RLE", (36, 4.5), (36, 1.5), side="r"); S.lab("p12", (36, 4.5), "up"); S.lab("led_en", (36, 1.5), "down", "LED_EN")
    return S


def sheet_loops():
    S = Sheet("C2_loops_multiplier", "CONTROL BOARD - sheet C2: voltage loop, soft start, multiplier, current loop",
              "U1A: output-voltage amplifier (setpoint = REF1 through the soft start; VR1 sets 343-380 V).  U2 AD633: "
              "W = VEA x vsin / 10 = current reference.  U1B: average-current amplifier, output CA -> TL494 DTC (sheet C5).")
    # ---- U1A: - = vfb, + = ss, out = vea
    A = S.opamp("U1", "A", (10, 20))
    S.lab("vfb", (0, 20), "left", "vfb (JCP2-1; 3 x 470k on the boost board)")
    S.w((0, 20), A["in1"])
    S.dot((3, 20)); S.two("RB0", (3, 20), (3, 16.5), side="l")
    S.two("RB3", (3, 16.5), (3, 13), side="l")
    V = S.el("VR1", e.Potentiometer().endpoints((3, 13), (3, 10)), {1: "start", 2: "tap", 3: "end"},
             lpos=(1.6, 11.5), ha="right", label="VR1\n1k 3296W\nSETPOINT")
    S.w(V["tap"], (V["tap"][0], 10), (3, 10)); S.lab("GND", (3, 10))
    S.dot((7, 20)); S.w((7, 20), (7, 30))
    S.dot((7, 25)); S.two("CPV", (7, 25), (15, 25), side="b")
    S.dot((7, 27.5)); S.two("RZ", (7, 27.5), (11, 27.5), side="t"); S.two("CZ", (11, 27.5), (15, 27.5), side="t")
    S.two("DZ2", (10.5, 30), (7, 30), side="t"); S.two("DZ1", (10.5, 30), (15, 30), side="t"); S.dot((10.5, 30))
    yv = A["out"][1]
    S.w(A["out"], (15, yv), (15, 30)); S.dot((15, yv)); S.dot((15, 25)); S.dot((15, 27.5))
    S.w((15, yv), (18.5, yv)); S.tp("TP4", (16.8, yv), loc="bottom"); S.lab("vea", (18.5, yv), "right", "vea")
    # soft start
    ys = A["in2"][1]
    S.w(A["in2"], (8, ys), (8, 10)); S.dot((8, ys))
    S.two("RSS", (5.4, 14), (8, 14), side="b"); S.lab("ref1", (5.4, 14), "left", "ref1"); S.dot((8, 14))
    S.dot((8, 15.5)); S.w((8, 15.5), (9.6, 15.5)); S.two("CSS", (9.6, 15.5), (9.6, 12.5), side="r"); S.lab("GND", (9.6, 12.5))
    S.two("DSS", (8, 10), (8, 7), side="r")
    S.two("RSSR", (8, 7), (8, 4), side="r"); S.lab("go", (8, 4), "down", "GO (low = reset)")
    # ---- U2 AD633 multiplier
    P = S.ic("U2", (24, 15), [(1, "X1", "left"), (2, "X2", "left"), (3, "Y1", "left"), (4, "Y2", "left"),
                              (8, "+VS", "top"), (5, "-VS", "bottom"), (7, "W", "right"), (6, "Z", "right")],
             size=(3.5, 5))
    S.stub(P[1], "vea", "l", 1.5, "vea"); S.stub(P[2], "GND", "l", 1.0); S.stub(P[3], "vsin", "l", 1.5, "vsin")
    S.stub(P[4], "GND", "l", 1.0); S.stub(P[8], "p15", "u", 1.0); S.stub(P[5], "n15", "d", 1.0)
    S.stub(P[6], "GND", "r", 1.0)
    S.w(P[7], (P[7][0] + 3, P[7][1])); S.tp("TP5", (P[7][0] + 1.5, P[7][1]), loc="bottom")
    S.lab("w", (P[7][0] + 3, P[7][1]), "right", "w (current reference)")
    # vsin filter
    S.lab("vsin", (35, 21), "left", "vsin (JCM-4)")
    S.w((35, 21), (40, 21))
    S.dot((36.5, 21)); S.two("RSB", (36.5, 21), (36.5, 17.5), side="r"); S.lab("GND", (36.5, 17.5))
    S.dot((38.5, 21)); S.two("CSB", (38.5, 21), (38.5, 17.5), side="r"); S.lab("GND", (38.5, 17.5))
    S.tp("TP7", (40, 21), loc="top")
    # ---- U1B current amplifier: - = can, + = GND, out = ca
    B = S.opamp("U1", "B", (24, 6), power=True)
    S.w(B["vd"], (B["vd"][0], 7.2)); S.lab("p15", (B["vd"][0], 7.2), "up")
    S.w(B["vs"], (B["vs"][0], 3.8)); S.lab("n15", (B["vs"][0], 3.8), "down")
    S.w(B["in2"], (23, B["in2"][1])); S.lab("GND", (23, B["in2"][1]))
    S.w((17, 6), B["in1"])
    S.two("RMO", (13, 6), (17, 6), side="t"); S.lab("w", (13, 6), "left", "w")
    S.dot((18.5, 6)); S.two("RCI", (18.5, 2.5), (18.5, 6), side="l"); S.lab("bneg", (18.5, 2.5), "down", "bneg (shunt -, JCP2-3)")
    S.dot((20, 6)); S.w((20, 6), (20, 11.5))
    S.dot((20, 9)); S.two("CFP", (20, 9), (29, 9), side="t")
    S.two("RF", (20, 11.5), (24.5, 11.5), side="t"); S.two("CFZ", (24.5, 11.5), (29, 11.5), side="t")
    yc = B["out"][1]
    S.w(B["out"], (29, yc), (29, 11.5)); S.dot((29, yc)); S.dot((29, 9))
    S.w((29, yc), (32, yc)); S.tp("TP6", (30.5, yc), loc="bottom"); S.lab("ca", (32, yc), "right", "ca (-> RDTC, sheet C5)")
    return S


def sheet_pwm():
    S = Sheet("C5_pwm_drive", "CONTROL BOARD - sheet C5: TL494 PWM, duty input (DTC), fault stop, LED_EN switch",
              "The TL494's own error amps are disabled; the current amp drives DTC (higher DTC = shorter pulse).  FAULT_N low "
              "turns QF on: DTC ~4 V, duty 0.  E1/E2 drive the TLP250H LED (on the boost board) through RLED; QE opens the "
              "LED return when LED_EN is low.")
    P = S.ic("U3", (14, 4), [(1, "1IN+", "left"), (2, "1IN-", "left"), (3, "FEEDBACK", "left"), (16, "2IN+", "left"),
                             (15, "2IN-", "left"), (5, "CT", "bottom"), (6, "RT", "bottom"), (7, "GND", "bottom"),
                             (4, "DTC", "top"), (12, "VCC", "right"), (8, "C1", "right"), (11, "C2", "right"),
                             (9, "E1", "right"), (10, "E2", "right"), (13, "OUTPUT CTRL", "right"), (14, "REF", "right")],
             size=(6, 8))
    S.stub(P[1], "GND", "l", 1.0); S.stub(P[16], "GND", "l", 1.0)
    S.stub(P[2], "p5", "l", 1.2, "+5 V REF"); S.stub(P[15], "p5", "l", 1.2, "+5 V REF")
    S.w(P[3], (P[3][0] - 0.8, P[3][1])); S.text((P[3][0] - 3.2, P[3][1] + 0.35), "n.c.", size=7)
    S.stub(P[7], "GND", "d", 1.0)
    S.stub(P[13], "GND", "r", 1.0)
    S.stub(P[14], "p5", "r", 1.2, "+5 V REF (pin 14 = REF out)")
    S.stub(P[12], "p12", "r", 1.2, "+12 V"); S.stub(P[8], "p12", "r", 1.2, "+12 V"); S.stub(P[11], "p12", "r", 1.2, "+12 V")
    # CT, RT
    ct, rt = P[5], P[6]
    S.w(ct, (ct[0], ct[1] - 1.5)); S.dot((ct[0], ct[1] - 1.5))
    S.two("CT", (ct[0], ct[1] - 1.5), (ct[0], ct[1] - 4.5), side="l"); S.lab("GND", (ct[0], ct[1] - 4.5))
    S.w((ct[0], ct[1] - 1.5), (ct[0] - 2, ct[1] - 1.5)); S.tp("TP11", (ct[0] - 2, ct[1] - 1.5), loc="left")
    S.two("RT", rt, (rt[0], rt[1] - 4.5), side="r"); S.lab("GND", (rt[0], rt[1] - 4.5))
    # E1 / E2 -> RLED -> leda ; QE in the LED return
    e1, e2 = P[9], P[10]
    xe = e1[0] + 2.0
    S.w(e1, (xe, e1[1])); S.w(e2, (xe, e2[1])); S.w((xe, e2[1]), (xe, e1[1])); S.dot((xe, e1[1]))
    S.w((xe, e1[1]), (xe + 1, e1[1]))
    S.two("RLED", (xe + 1, e1[1]), (xe + 5, e1[1]), side="t")
    S.lab("leda", (xe + 5, e1[1]), "right", "LED A (JCP1-3 -> TLP250H pin 2)")
    yq = e1[1] - 6
    Q = S.bjt("QE", (xe + 5, yq), side="r")
    S.w(Q["collector"], (Q["collector"][0], yq + 2.2))
    S.lab("ledk", (Q["collector"][0], yq + 2.2), "right", "LED K (JCP1-4 <- TLP250H pin 3)")
    S.w(Q["emitter"], (Q["emitter"][0], yq - 1.4)); S.lab("GND", (Q["emitter"][0], yq - 1.4))
    S.w(Q["base"], (xe + 3.5, yq)); S.dot((xe + 3.5, yq))
    S.two("RQE1", (xe - 0.5, yq), (xe + 3.5, yq), side="t"); S.lab("led_en", (xe - 0.5, yq), "left", "LED_EN")
    S.two("RQE2", (xe + 3.5, yq), (xe + 3.5, yq - 3.5), side="l"); S.lab("GND", (xe + 3.5, yq - 3.5))
    # DTC network above the chip
    d = P[4]
    yb = d[1] + 4.5
    S.w(d, (d[0], yb))
    xl = d[0] - 9
    S.w((xl, yb), (d[0], yb)); S.dot((d[0] - 1.5, yb)); S.dot((d[0] - 3, yb)); S.dot((d[0] - 4.5, yb))
    S.two("RDTC", (xl - 4, yb), (xl, yb), side="b"); S.lab("ca", (xl - 4, yb), "left", "ca (current amp, sheet C2)")
    S.two("DZ3", (d[0] - 1.5, yb - 3.2), (d[0] - 1.5, yb), side="r"); S.lab("GND", (d[0] - 1.5, yb - 3.2))
    S.two("DDTC", (d[0] - 3, yb - 3.2), (d[0] - 3, yb), side="l"); S.lab("GND", (d[0] - 3, yb - 3.2))
    xq = d[0] - 4.5
    S.two("DQ", (xq, yb + 3), (xq, yb), side="l")
    F = S.bjt("QF", (xq - 0.75, yb + 6.7), side="r")
    S.two("RQC", (xq, yb + 5.6), (xq, yb + 3), side="l")
    S.w(F["collector"], (xq, yb + 5.6))
    S.w(F["emitter"], (F["emitter"][0], yb + 8.6)); S.lab("p5", (F["emitter"][0], yb + 8.6), "up")
    S.w(F["base"], (xq - 2.2, yb + 6.7))
    S.two("RQB", (xq - 2.2, yb + 6.7), (xq - 6, yb + 6.7), side="t")
    xf = xq - 6
    S.dot((xf, yb + 6.7)); S.w((xf, yb + 6.7), (xf - 3, yb + 6.7))
    S.two("RFP", (xf, yb + 10.2), (xf, yb + 6.7), side="r"); S.lab("p5", (xf, yb + 10.2), "up")
    S.dot((xf - 1.5, yb + 6.7)); S.two("CFN", (xf - 1.5, yb + 6.7), (xf - 1.5, yb + 3.2), side="l"); S.lab("GND", (xf - 1.5, yb + 3.2))
    S.tp("TP9", (xf - 3, yb + 6.7), loc="top")
    S.w((xf - 3, yb + 6.7), (xf - 4.5, yb + 6.7)); S.lab("fault_n", (xf - 4.5, yb + 6.7), "left", "FAULT_N")
    return S


def tl431(S, ref, x, ytop, ybot):
    """TL431 as the usual shunt-regulator symbol: cathode K on top, anode A at the bottom, ref R tied to K."""
    S.d.add(e.Zener().endpoints((x, ybot), (x, ytop)))
    my = (ytop + ybot) / 2
    S.d.add(e.Line().endpoints((x - 0.25, my), (x - 1.2, my)))
    S.d.add(e.Label().at((x + 0.5, my)).label(f"{ref}\n{PART[ref][2]}\nK top, A bottom,\nR (left) tied to K", fontsize=7.5,
                                                halign="left", valign="center"))
    S._pin(ref, "K", (x, ytop)); S._pin(ref, "A", (x, ybot)); S._pin(ref, "R", (x - 1.2, my))
    S.w((x - 1.2, my), (x - 1.2, ytop), (x, ytop))


def sheet_supply():
    S = Sheet("C1_supply_refs", "CONTROL BOARD - sheet C1: connectors, +-15 V module, references, decoupling, test points",
              "Every decoupling capacitor sits at the pins of the chip named in its note (netlist.py).  REF1 sets the output "
              "voltage; REF2 is used only by the protections (two separate TL431B on purpose).")
    # connectors (pins listed bottom-to-top)
    J = S.ic("JCM", (0, 22), [(4, "4", "right"), (3, "3", "right"), (2, "2", "right"), (1, "1", "right")], size=(2.5, 4.5),
             label="JCM\nfrom mains\nboard JMC")
    S.stub(J[1], "p12", "r", 1.5, "+12 V"); S.stub(J[2], "GND", "r", 1.5); S.stub(J[3], "go", "r", 1.5, "GO")
    S.stub(J[4], "vsin", "r", 1.5, "vsin")
    J = S.ic("JCP1", (0, 14), [(4, "4", "right"), (3, "3", "right"), (2, "2", "right"), (1, "1", "right")], size=(2.5, 4.5),
             label="JCP1\nto boost\nboard JPC1")
    S.stub(J[1], "p12", "r", 1.5, "+12 V"); S.stub(J[2], "GND", "r", 1.5); S.stub(J[3], "leda", "r", 1.5, "LED A")
    S.stub(J[4], "ledk", "r", 1.5, "LED K")
    J = S.ic("JCP2", (0, 6), [(4, "4", "right"), (3, "3", "right"), (2, "2", "right"), (1, "1", "right")], size=(2.5, 4.5),
             label="JCP2\nfrom boost\nboard JPC2")
    S.stub(J[1], "vfb", "r", 1.5, "vfb"); S.stub(J[2], "ovpa", "r", 1.5, "ovpa"); S.stub(J[3], "bneg", "r", 1.5, "bneg (shunt -)")
    S.stub(J[4], "GND", "r", 1.5)
    # +-15 V module
    M = S.ic("PM1", (12, 22), [(2, "GND", "left"), (1, "Vin", "left"), (5, "-Vo", "right"), (6, "0V", "right"), (7, "+Vo", "right")],
             size=(3.5, 4.5), label="PM1\nMPE-12D15")
    S.stub(M[1], "p12", "l", 1.5, "+12 V"); S.stub(M[2], "GND", "l", 1.2)
    S.stub(M[7], "p15", "r", 1.5, "+15 V"); S.stub(M[6], "GND", "r", 1.2); S.stub(M[5], "n15", "r", 1.5, "-15 V")
    # references
    S.two("RR1", (27, 26), (27, 23), side="r"); S.lab("p15", (27, 26), "up")
    tl431(S, "U7", 27, 20, 17); S.w((27, 23), (27, 20)); S.dot((27, 20)); S.lab("GND", (27, 17))
    S.w((27, 21.5), (30, 21.5)); S.dot((27, 21.5)); S.tp("TP2", (29, 21.5), loc="top"); S.lab("ref1", (30, 21.5), "right", "ref1 2.495 V")
    S.two("RR2", (37, 26), (37, 23), side="r"); S.lab("p15", (37, 26), "up")
    tl431(S, "U8", 37, 20, 17); S.w((37, 23), (37, 20)); S.dot((37, 20)); S.lab("GND", (37, 17))
    S.w((37, 21.5), (40, 21.5)); S.dot((37, 21.5)); S.tp("TP3", (39, 21.5), loc="top"); S.lab("ref2", (40, 21.5), "right", "ref2 2.495 V")
    # decoupling rails
    def row(net, y, refs, x0=14, dx=3.2, neg=False):
        S.lab(net, (x0 - 2, y), "left"); S.w((x0 - 2, y), (x0 + dx * (len(refs) - 1), y))
        for i, r in enumerate(refs):
            x = x0 + dx * i
            S.dot((x, y))
            if neg:
                S.two(r, (x, y - 3), (x, y), side="r")       # pin 1 / + = GND at the bottom, n15 on the rail
            else:
                S.two(r, (x, y), (x, y - 3), side="r")
            S.lab("GND", (x, y - 3))
            S.text((x + 0.4, y - 3.3), PART[r][4][:34], size=6.5)
    row("p12", 12, ["CC1", "CC2", "CC3", "CU5", "CU7", "CU8", "CU9"])
    row("p15", 6, ["CC4", "CC6", "CU1", "CU3", "CU10"])
    row("n15", 0, ["CC5", "CC7", "CU2", "CU4", "CU11"], neg=True)
    row("p5", -6, ["CU6"])
    S.tp("TP1", (26, -7), loc="top"); S.w((26, -7), (26, -8)); S.lab("GND", (26, -8))
    S.tp("TP10", (31, -7), loc="top"); S.w((31, -7), (31, -8)); S.lab("GND", (31, -8))
    return S


def sheet_mains():
    S = Sheet("M1_mains_board", "MAINS BOARD - sheet M1: inlet, fuse, filter, 12 V supply, inrush NTC + relay, mains-shape sense",
              "DANGER: every node here is at mains potential, and so is the whole circuit (no isolation transformer).  "
              "L1 windings: live 1 -> 4, neutral 2 -> 3 (dots at 1 and 2).")
    yL, yN = 12, 6
    J = S.ic("JM", (-4, 7.4), [(3, "PE", "right"), (2, "N", "right"), (1, "L", "right")], size=(2.2, 3.5),
             label="JM\nmains in")
    S.w(J[1], (-0.5, J[1][1]), (-0.5, yL), (1, yL))
    S.w(J[2], (0.5, J[2][1]), (0.5, yN), (14, yN))
    S.w(J[3], (0, J[3][1]), (0, 2)); S.lab("pe", (0, 2), "down", "PE (earth: green-yellow)")
    S.two("F1", (1, yL), (4, yL), side="t")
    S.w((4, yL), (14, yL))
    S.dot((6, yL)); S.dot((6, yN)); S.two("RV1", (6, yL), (6, yN), side="r", label="RV1\n14D471K\nvaristor")
    S.dot((8.5, yL)); S.dot((8.5, yN)); S.two("CX1", (8.5, yL), (8.5, yN), side="r")
    S.dot((11.5, yL)); S.dot((11.5, yN)); S.two("RB1", (11.5, yL), (11.5, 9), side="r"); S.two("RB2", (11.5, 9), (11.5, yN), side="r")
    S.el("L1", e.Inductor2(loops=3).endpoints((14, yL), (18, yL)), {1: "start", 4: "end"})
    S.el("L1", e.Inductor2(loops=3).endpoints((14, yN), (18, yN)), {2: "start", 3: "end"},
         label="L1  744824101\ncommon-mode choke 1 mH", lpos=(14.3, 9.0))
    S.d.add(e.Dot(radius=0.12).at((14.3, yL + 0.6))); S.d.add(e.Dot(radius=0.12).at((14.3, yN + 0.6)))
    S.w((18, yL), (26, yL)); S.w((18, yN), (40, yN))
    S.dot((20, yL)); S.dot((20, yN)); S.two("CY1", (20, yL), (20, 9), side="r"); S.two("CY2", (20, yN), (20, 9), side="r")
    S.w((20, 9), (21.5, 9)); S.lab("pe", (21.5, 9), "right", "PE")
    # HLK-10M12
    S.dot((23, yL)); S.dot((23.8, yN))
    H = S.ic("PS1", (22.5, -4.5), [(2, "AC", "left"), (1, "AC", "left"), (3, "-Vo", "right"), (4, "+Vo", "right")],
             size=(3.5, 3), label="PS1\nHLK-10M12")
    S.w((23, yL), (23, 3.5), (H[1][0] - 1.6, 3.5), (H[1][0] - 1.6, H[1][1]), H[1])
    S.w((23.8, yN), (23.8, 2.5), (H[2][0] - 0.8, 2.5), (H[2][0] - 0.8, H[2][1]), H[2])
    S.stub(H[4], "p12", "r", 1.5, "+12 V"); S.stub(H[3], "GND", "r", 1.0)
    # inrush: NTC1 + NTC2 bridged by K1 contacts
    S.dot((26, yL)); S.w((26, yL), (26, yL + 3))
    S.two("NTC1", (26, yL), (29.5, yL), side="b"); S.two("NTC2", (29.5, yL), (33, yL), side="b")
    S.el("K1", e.Switch().endpoints((26, yL + 3), (33, yL + 3)), {3: "start", 4: "end"},
         label="K1 contacts (COM 3 -> NO 4)", lpos=(27.0, yL + 4.0))
    S.w((33, yL + 3), (33, yL)); S.dot((33, yL)); S.w((33, yL), (40, yL))
    J = S.ic("JBA", (41.5, 7.4), [(2, "2", "left"), (1, "1", "left")], size=(2.5, 3.0), label="JBA\nto MB3510\nAC terminals")
    S.w((40, yL), (40.6, yL), (40.6, J[1][1]), J[1])
    S.w((40, yN), (40.6, yN), (40.6, J[2][1]), J[2])
    # relay coil, driver
    S.el("K1", e.RBox().endpoints((36, -2), (36, -5.5)), {2: "start", 1: "end"}, label="K1 coil\nJQX-102F 12 V", lpos=(36.5, -3.75))
    S.lab("p12", (36, -2), "up"); S.dot((36, -2)); S.dot((36, -5.5))
    S.w((36, -2), (38.5, -2)); S.two("DK1", (38.5, -5.5), (38.5, -2), side="r"); S.w((36, -5.5), (38.5, -5.5))
    N = S.el("QK1", e.NFet().right().reverse().at((34.6, -7.0)).anchor("gate"), {"D": "drain", "G": "gate", "S": "source"},
             label="QK1\n2N7000", lpos=(37.0, -7.0))
    S.w(N["drain"], (36, -5.5))
    S.w(N["source"], (N["source"][0], -9.5)); S.lab("GND", (N["source"][0], -9.5))
    S.w(N["gate"], (32, -7.0)); S.dot((33, -7.0))
    S.two("RK1", (33, -7.0), (33, -10.0), side="l"); S.lab("GND", (33, -10.0)); S.lab("go", (32, -7.0), "left", "GO")
    # 12 V caps
    S.lab("p12", (24, -10), "left"); S.w((24, -10), (28, -10))
    S.dot((25.5, -10)); S.two("CP1", (25.5, -10), (25.5, -13), side="r"); S.lab("GND", (25.5, -13))
    S.two("CP2", (28, -10), (28, -13), side="r"); S.lab("GND", (28, -13))
    # mains-shape sense (taken after the choke, before the NTC)
    S.lab("l2", (2, -2), "left", "L after choke (l2)"); S.lab("nn", (2, -5), "left", "N after choke (nn)")
    S.two("DSL", (2, -2), (5, -2), side="t"); S.two("DSN", (2, -5), (5, -5), side="b")
    S.w((5, -2), (5, -5)); S.dot((5, -3.5)); S.w((5, -3.5), (6, -3.5))
    S.two("RS1", (6, -3.5), (9.5, -3.5), side="t"); S.two("RS2", (9.5, -3.5), (13, -3.5), side="t")
    S.two("RS3", (13, -3.5), (16.5, -3.5), side="t"); S.lab("vsin", (16.5, -3.5), "right", "vsin (<= 6 V) -> JMC-4")
    S.lab("l2", (23, 3.5), "right", "l2"); S.lab("nn", (23.8, 2.5), "right", "nn")
    # JMC to control board
    J = S.ic("JMC", (2, -13), [(4, "4", "right"), (3, "3", "right"), (2, "2", "right"), (1, "1", "right")], size=(2.5, 4.5),
             label="JMC\nto control\nboard JCM")
    S.stub(J[1], "p12", "r", 1.5, "+12 V"); S.stub(J[2], "GND", "r", 1.5); S.stub(J[3], "go", "r", 1.5, "GO")
    S.stub(J[4], "vsin", "r", 1.5, "vsin")
    return S


def sheet_boost():
    S = Sheet("P1_boost_board", "BOOST BOARD - sheet P1: DC filter, shunt, boost switch, output, gate driver, sense dividers",
              "DANGER: up to 394 V DC and mains potential.  RSH pin 1 is the STAR POINT: every GND meets there.  "
              "The MB3510 bridge is off the board (wired to JBD).")
    yH, y0 = 12, 0
    J = S.ic("JBD", (-4, 4.4), [(2, "-", "right"), (1, "+", "right")], size=(2.2, 3.0), label="JBD\nfrom bridge")
    S.w(J[1], (-0.5, J[1][1]), (-0.5, yH), (5, yH))
    S.w(J[2], (0, J[2][1]), (0, y0), (16, y0))
    S.dot((2, yH)); S.w((2, yH), (2, 18))
    S.two("D2", (2, 18), (27, 18), side="t", label="D2  1N5408  (charges the caps at plug-in)")
    S.w((27, 18), (27, yH))
    S.dot((4, yH)); S.w((4, yH), (4, 15)); S.two("RPDC", (4, 15), (9.5, 15), side="t"); S.w((9.5, 15), (9.5, yH))
    S.two("LDC", (5, yH), (9.5, yH), side="b")
    S.dot((9.5, yH)); S.w((9.5, yH), (17, yH))
    S.dot((11.5, yH)); S.dot((11.5, y0)); S.two("CBUS", (11.5, yH), (11.5, y0), side="r")
    S.dot((14, yH)); S.dot((14, y0)); S.two("CDB", (14, yH), (14, 6), side="r"); S.two("RDB", (14, 6), (14, y0), side="r")
    S.two("RSH", (19, y0), (16, y0), side="b", label="RSH 0.1R 3W\npin 1 = STAR")
    S.w((19, y0), (46, y0))
    # boost inductor (on the board since 2026-12-28)
    S.el("L2", e.Inductor2(loops=4).endpoints((17, yH), (20.6, yH)), {1: "start", 2: "end"},
         label="L2  500 uH\n(Prototype-2 inductor)", lpos=(18.8, yH + 1.3))
    S.w((20.6, yH), (22, yH))
    # Q1, D3
    Q = S.el("Q1", e.NFet().right().reverse().at((20.63, 6)).anchor("gate"), {"D": "drain", "G": "gate", "S": "source"},
             label="Q1 IRF840\n(on heatsink)", lpos=(22.6, 6))
    S.w((Q["drain"][0], yH), Q["drain"]); S.dot((Q["drain"][0], yH))
    S.w(Q["source"], (Q["source"][0], y0)); S.dot((Q["source"][0], y0))
    S.w(Q["gate"], (19.5, 6)); S.lab("gate", (19.5, 6), "left", "gate")
    S.w((Q["drain"][0], yH), (23, yH))
    S.el("D3", e.Diode().endpoints((23, yH), (27, yH)), {"A1": "start", "A2": "start", "K": "end"},
         label="D3 MUR1660CT\n(both anodes)", lpos=(23.4, yH + 1.2))
    S.dot((27, yH)); S.w((27, yH), (44, yH))
    S.dot((28.5, yH)); S.dot((28.5, y0)); S.two("CHF", (28.5, yH), (28.5, y0), side="r")
    S.dot((31.5, yH)); S.dot((31.5, y0)); S.two("C1", (31.5, yH), (31.5, 6), side="l"); S.two("C2", (31.5, 6), (31.5, y0), side="l")
    S.w((31.5, 6), (33, 6)); S.dot((31.5, 6))
    S.dot((33, yH)); S.dot((33, y0)); S.two("RBAL1", (33, yH), (33, 6), side="r"); S.two("RBAL2", (33, 6), (33, y0), side="r")
    # sense dividers
    S.dot((36, yH)); S.two("RT1", (36, yH), (36, 9), side="l"); S.two("RT2", (36, 9), (36, 6), side="l")
    S.two("RT3", (36, 6), (36, 3), side="l"); S.lab("vfb", (36, 3), "down", "vfb")
    S.dot((38.5, yH)); S.two("RO1", (38.5, yH), (38.5, 9), side="r"); S.two("RO2", (38.5, 9), (38.5, 6), side="r")
    S.two("RO3", (38.5, 6), (38.5, 3), side="r"); S.lab("ovpa", (38.5, 3), "down", "ovpa")
    S.dot((41.5, yH)); S.two("RJ1", (41.5, yH), (41.5, 9), side="r"); S.two("RJ2", (41.5, 9), (41.5, 6), side="r")
    S.two("JP1", (41.5, 6), (41.5, 3), side="r", label="JP1\nbring-up\nonly"); S.lab("vfb", (41.5, 3), "down", "vfb")
    J = S.ic("JO", (45.2, 4.4), [(2, "-", "left"), (1, "+", "left")], size=(2.2, 3.0), label="JO\nto load")
    S.w((44, yH), (44, J[1][1]), J[1]); S.w((44.6, y0), (44.6, J[2][1]), J[2])
    # gate driver
    U = S.ic("U20", (8, -12), [(6, "VO", "right"), (5, "GND", "right"), (8, "VCC", "right"), (3, "LED K", "left"),
                                (2, "LED A", "left")], size=(4, 4.5), label="U20\nTLP250H")
    S.stub(U[2], "leda", "l", 1.5, "LED A (JPC1-3)"); S.stub(U[3], "ledk", "l", 1.5, "LED K (JPC1-4)")
    S.stub(U[5], "GND", "r", 1.2)
    S.w(U[8], (14, U[8][1])); S.lab("p12", (14, U[8][1]), "up")
    S.dot((14, U[8][1])); S.w((14, U[8][1]), (17, U[8][1]))
    S.dot((15.5, U[8][1])); S.two("CG1", (15.5, U[8][1]), (15.5, U[8][1] - 3), side="r"); S.lab("GND", (15.5, U[8][1] - 3))
    S.two("CG2", (17, U[8][1]), (17, U[8][1] - 3), side="r"); S.lab("GND", (17, U[8][1] - 3))
    yg = U[6][1] - 3.5
    S.w(U[6], (U[6][0] + 0.8, U[6][1]), (U[6][0] + 0.8, yg), (12.5, yg))
    S.two("RG", (12.5, yg), (16.5, yg), side="b"); S.dot((18, yg)); S.w((16.5, yg), (21, yg)); S.lab("gate", (21, yg), "right", "gate (Q1)")
    S.dot((18, yg)); S.two("RGS", (18, yg), (18, yg - 3), side="l"); S.lab("GND", (18, yg - 3))
    S.dot((19.5, yg)); S.two("DZG", (19.5, yg - 3), (19.5, yg), side="r"); S.lab("GND", (19.5, yg - 3))
    # board-to-board connectors
    J = S.ic("JPC1", (27, -14), [(4, "4", "right"), (3, "3", "right"), (2, "2", "right"), (1, "1", "right")], size=(2.5, 4.5),
             label="JPC1\nto control\nJCP1")
    S.stub(J[1], "p12", "r", 1.5, "+12 V"); S.stub(J[2], "GND", "r", 1.5); S.stub(J[3], "leda", "r", 1.5, "LED A")
    S.stub(J[4], "ledk", "r", 1.5, "LED K")
    J = S.ic("JPC2", (37, -14), [(4, "4", "right"), (3, "3", "right"), (2, "2", "right"), (1, "1", "right")], size=(2.5, 4.5),
             label="JPC2\nto control\nJCP2")
    S.stub(J[1], "vfb", "r", 1.5, "vfb"); S.stub(J[2], "ovpa", "r", 1.5, "ovpa"); S.stub(J[3], "bneg", "r", 1.5, "bneg (twist with 4)")
    S.stub(J[4], "GND", "r", 1.5)
    S.lab("bneg", (16, y0), "down", "bneg")
    S.lab("GND", (46, y0))
    return S


if __name__ == "__main__":
    sheets = [sheet_supply(), sheet_loops(), sheet_pwm(), sheet_ovp(), sheet_bo_go(), sheet_mains(), sheet_boost()]
    for S in sheets:
        S.save()
    errs = check(sheets)
    for x in errs:
        print(x)
    print(f"{len(errs)} problems")
