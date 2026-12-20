"""Second-method check of the web checker's feed minutes per tool.

Written separately from docs/gcode-checker/engine.js, with a different arc method:
arcs are cut into short straight chords (at most 0.1 degree each) and the chord lengths are summed,
instead of using the closed-form r x angle. R-format arcs get their center by geometry.

Usage:
  node gcode_checker/run_engine.js            # writes outputs/engine_results.csv
  python gcode_checker/verify_gcode.py        # writes outputs/reference_results.csv and the comparison
"""
import csv, math, pathlib, re, sys

HERE = pathlib.Path(__file__).resolve().parent
TOKEN = re.compile(r"([A-Z])([-+]?(?:\d+\.?\d*|\.\d+))")
CYCLE_IN = {73, 76, 81, 82, 83, 86, 88}       # feed in only
CYCLE_INOUT = {74, 84, 85, 89}                # feed in and back out

def clean(line):
    line = re.sub(r"\([^)]*\)", " ", line)
    line = line.split(";")[0]
    return line.upper().replace(" ", "").replace("\t", "")

def chord_sum(cx, cy, x0, y0, x1, y1, ccw, dz, full_if_same=True):
    a0, a1 = math.atan2(y0 - cy, x0 - cx), math.atan2(y1 - cy, x1 - cx)
    r0, r1 = math.hypot(x0 - cx, y0 - cy), math.hypot(x1 - cx, y1 - cy)
    span = (a1 - a0) if ccw else (a0 - a1)
    span = span % (2 * math.pi)
    if span < 1e-9:
        span = 2 * math.pi
    n = max(8, int(math.ceil(math.degrees(span) / 0.1)))
    total, px, py, pz = 0.0, x0, y0, 0.0
    for k in range(1, n + 1):
        f = k / n
        ang = a0 + (span * f if ccw else -span * f)
        r = r0 + (r1 - r0) * f
        qx, qy, qz = cx + r * math.cos(ang), cy + r * math.sin(ang), dz * f
        total += math.dist((px, py, pz), (qx, qy, qz))
        px, py, pz = qx, qy, qz
    return total

def r_center(x0, y0, x1, y1, R, ccw):
    mx, my = (x0 + x1) / 2, (y0 + y1) / 2
    d = math.hypot(x1 - x0, y1 - y0)
    h = math.sqrt(max(0.0, R * R - (d / 2) ** 2))
    ux, uy = (x1 - x0) / d, (y1 - y0) / d
    # left normal of the chord; a CCW arc under 180 degrees has its center on the left
    nx, ny = -uy, ux
    side = 1 if ccw else -1
    if R < 0:
        side = -side
    return mx + side * h * nx, my + side * h * ny

def minutes_per_tool(text):
    lines = text.splitlines()
    nocomment = "\n".join(clean(l) for l in lines)
    has_m6 = re.search(r"M0*6(?!\d)", nocomment) is not None
    unit, absolute, abs_ij, plane, fmode = 1.0, True, False, 17, 94
    motion, F, S = 0, None, 0.0
    pos = [0.0, 0.0, 0.0]
    tool, pend = "none", None
    cR = cZ = init_z = None
    ret_init = True
    tot = {}
    for raw in lines:
        if raw.lstrip().startswith("/"):
            continue
        s = clean(raw)
        if not s or s == "%":
            continue
        if "#" in s or "[" in s or s.startswith("O<") or re.match(r"O\d+(SUB|CALL|IF|WHILE|DO|REPEAT|END|RETURN)", s):
            continue
        words = TOKEN.findall(s)
        g = [round(float(v), 1) for k, v in words if k == "G"]
        m = [float(v) for k, v in words if k == "M"]
        w = {k: float(v) for k, v in words if k not in "GM"}
        for c in g:
            if c == 20: unit = 25.4
            elif c == 21: unit = 1.0
            elif c == 90: absolute = True
            elif c == 91: absolute = False
            elif c == 90.1: abs_ij = True
            elif c == 91.1: abs_ij = False
            elif c in (17, 18, 19): plane = int(c)
            elif c in (93, 94, 95): fmode = int(c)
            elif c == 98: ret_init = True
            elif c == 99: ret_init = False
        if "F" in w:
            F = w["F"] * (1.0 if fmode == 93 else unit)
        if "S" in w:
            S = w["S"]
        if "T" in w:
            pend = str(int(round(w["T"])))
            if not has_m6:
                tool = pend
        if 6 in m and pend is not None:
            tool = pend
        if 92 in g:
            for i, a in enumerate("XYZ"):
                if a in w: pos[i] = w[a] * unit
            continue
        if any(c in (4, 10, 28, 30, 52, 53) for c in g):
            continue
        for c in g:
            if c in (0, 1, 2, 3): motion = int(c)
            elif c == 80: motion = None
            elif c in CYCLE_IN or c in CYCLE_INOUT:
                if motion != int(c): init_z = pos[2]
                motion = int(c)
        axis = any(a in w for a in "XYZ")
        new_cycle = any(c in CYCLE_IN or c in CYCLE_INOUT for c in g)
        arcw = motion in (2, 3) and any(a in w for a in "IJKR")
        if not (axis or arcw or new_cycle):
            continue

        def rate(length):
            if fmode == 93: return 1.0 / F if F else float("nan")
            if fmode == 95: return length / (F * S) if F and S else float("nan")
            return length / F if F else float("nan")

        if motion is None:
            for i, a in enumerate("XYZ"):
                if a in w: pos[i] = w[a] * unit if absolute else pos[i] + w[a] * unit
            continue
        if motion in CYCLE_IN or motion in CYCLE_INOUT:
            if "R" in w: cR = w["R"] * unit
            if "Z" in w: cZ = w["Z"] * unit
            if init_z is None: init_z = pos[2]
            reps = int(round(w.get("L", w.get("K", 1)))) or 1
            for _ in range(max(1, reps)):
                for i, a in enumerate("XY"):
                    if a in w: pos[i] = w[a] * unit if absolute else pos[i] + w[a] * unit
                if cR is None or cZ is None: break
                top = cR if absolute else init_z + cR
                bottom = cZ if absolute else top + cZ
                depth = top - bottom
                if depth <= 0: break
                L = depth * (2 if motion in CYCLE_INOUT else 1)
                t = rate(L)
                if t == t: tot[tool] = tot.get(tool, 0.0) + t
                pos[2] = init_z if ret_init else top
            continue
        new = list(pos)
        for i, a in enumerate("XYZ"):
            if a in w: new[i] = w[a] * unit if absolute else pos[i] + w[a] * unit
        if motion == 0:
            pos = new; continue
        if motion == 1:
            L = math.dist(pos, new)
        else:
            idx, offs = {17: ((0, 1, 2), "IJ"), 18: ((2, 0, 1), "KI"), 19: ((1, 2, 0), "JK")}[plane]
            p, q = [pos[i] for i in idx], [new[i] for i in idx]
            ccw = motion == 3
            if "R" in w:
                if math.hypot(q[0] - p[0], q[1] - p[1]) < 1e-12:
                    pos = new; continue
                cx, cy = r_center(p[0], p[1], q[0], q[1], w["R"] * unit, ccw)
            else:
                if offs[0] not in w and offs[1] not in w:
                    pos = new; continue
                o1, o2 = w.get(offs[0], 0.0) * unit, w.get(offs[1], 0.0) * unit
                cx, cy = (o1, o2) if abs_ij else (p[0] + o1, p[1] + o2)
                if math.hypot(p[0] - cx, p[1] - cy) < 1e-12:
                    pos = new; continue
            turns = int(w.get("P", 1))
            if turns > 1:   # extra full turns (LinuxCNC P word): planar length plus whole circles, then the helix
                r = math.hypot(p[0] - cx, p[1] - cy)
                planar = chord_sum(cx, cy, p[0], p[1], q[0], q[1], ccw, 0.0) + 2 * math.pi * r * (turns - 1)
                L = math.hypot(planar, q[2] - p[2])
            else:
                L = chord_sum(cx, cy, p[0], p[1], q[0], q[1], ccw, q[2] - p[2])
        if L > 1e-9 or fmode == 93:
            t = rate(L)
            if t == t: tot[tool] = tot.get(tool, 0.0) + t
        pos = new
    return tot

def main():
    files = sorted((HERE / "samples").glob("*.nc")) + sorted((HERE / "samples" / "public").glob("*"))
    out = HERE / "outputs"; out.mkdir(exist_ok=True)
    rows = []
    for f in files:
        for tool, mins in minutes_per_tool(f.read_text(errors="replace")).items():
            if tool == "none" and mins == 0: continue
            rows.append({"file": f.name, "tool": tool, "ref_min": mins})
    with open(out / "reference_results.csv", "w", newline="") as fh:
        wr = csv.DictWriter(fh, fieldnames=["file", "tool", "ref_min"]); wr.writeheader(); wr.writerows(rows)
    eng = {}
    ep = out / "engine_results.csv"
    if not ep.exists():
        sys.exit("Run node gcode_checker/run_engine.js first.")
    for r in csv.DictReader(open(ep)):
        eng[(r["file"], r["tool"])] = float(r["feed_min"])
    ref = {(r["file"], r["tool"]): r["ref_min"] for r in rows}
    keys = sorted(set(eng) | set(ref))
    lines, ok = [], 0
    for k in keys:
        e, r = eng.get(k), ref.get(k)
        if e is None or r is None:   # a tool listed on one side only must have zero minutes
            e, r = e or 0.0, r or 0.0
        rel = abs(e - r) / max(abs(r), 1e-9)
        good = rel <= 1e-4 or abs(e - r) < 1e-6
        ok += good
        lines.append(f"{'PASS' if good else 'FAIL'}  {k[0]:34s} T{k[1]:>4s}  engine {e:10.4f}  reference {r:10.4f} min  diff {100*rel:.5f}%")
    lines.append(f"\n{ok} of {len(keys)} tool totals agree within 0.01%")
    (out / "cross_check.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))

if __name__ == "__main__":
    main()
