/* G-code tool-life checker engine.
 * Parses RS274 / Fanuc-style milling G-code, totals feed-move minutes per tool,
 * compares them to tool-life limits and finds tool-change points.
 * Runs in the browser (window.GCodeLife) and in Node (module.exports) for tests.
 * Independent study by Wasima Raisha Hussain. https://github.com/R-R-H/tool-change-policy
 */
(function (root) {
  "use strict";
  const TAU = 2 * Math.PI, EPS = 1e-9;
  const CYCLES = { 73: "peck", 74: "tap", 76: "bore", 81: "drill", 82: "drill", 83: "peck",
    84: "tap", 85: "bore_feed_out", 86: "bore", 88: "bore", 89: "bore_feed_out" };
  // cycles that feed back out of the hole as well as in
  const FEED_OUT = new Set([74, 84, 85, 89]);

  function stripComments(raw) {
    const comments = [];
    let s = raw.replace(/\(([^)]*)\)/g, (_, c) => { comments.push(c.trim()); return " "; });
    const sc = s.indexOf(";");
    if (sc >= 0) { comments.push(s.slice(sc + 1).trim()); s = s.slice(0, sc); }
    return { code: s, comments };
  }

  function parseWords(code) {
    const s = code.toUpperCase().replace(/\s+/g, "");
    const words = [], bad = [];
    const re = /([A-Z])([-+]?(?:\d+\.?\d*|\.\d+))/g;
    let m, last = 0;
    while ((m = re.exec(s))) {
      if (m.index > last) bad.push(s.slice(last, m.index));
      words.push([m[1], parseFloat(m[2])]); last = re.lastIndex;
    }
    if (last < s.length) bad.push(s.slice(last));
    return { words, bad: bad.filter(Boolean) };
  }

  /* Arc length in the active plane. p0, p1: [a1, a2, lin] start/end in plane axes.
   * c: offsets [o1, o2] (incremental unless absIJ), r: R word or null, cw: true for G2. */
  function arcLength(p0, p1, off, r, cw, absIJ, turns) {
    const dLin = p1[2] - p0[2];
    let rad, sweep;
    if (r !== null && r !== undefined) {
      const d = Math.hypot(p1[0] - p0[0], p1[1] - p0[1]);
      rad = Math.abs(r);
      if (d < EPS) return { len: NaN, err: "R-format arc with identical start and end" };
      const ratio = Math.min(1, d / (2 * rad));
      if (d / (2 * rad) > 1 + 1e-4) return { len: NaN, err: "arc radius smaller than half the chord" };
      sweep = 2 * Math.asin(ratio);
      if (r < 0) sweep = TAU - sweep;
    } else {
      const c1 = absIJ ? off[0] : p0[0] + off[0], c2 = absIJ ? off[1] : p0[1] + off[1];
      const r0 = Math.hypot(p0[0] - c1, p0[1] - c2), r1 = Math.hypot(p1[0] - c1, p1[1] - c2);
      if (r0 < EPS) return { len: NaN, err: "arc with zero radius" };
      rad = (r0 + r1) / 2;
      const a0 = Math.atan2(p0[1] - c2, p0[0] - c1), a1 = Math.atan2(p1[1] - c2, p1[0] - c1);
      sweep = cw ? a0 - a1 : a1 - a0;
      while (sweep <= 1e-9) sweep += TAU;          // same point = full circle
      while (sweep > TAU + 1e-9) sweep -= TAU;
      if (Math.abs(r0 - r1) > Math.max(0.01, 0.002 * rad)) {
        const l = Math.hypot(rad * sweep, dLin);
        return { len: l, warn: `arc start and end radius differ (${r0.toFixed(3)} vs ${r1.toFixed(3)} mm)` };
      }
    }
    if (turns && turns > 1) sweep += TAU * (turns - 1);
    return { len: Math.hypot(rad * sweep, dLin) };
  }

  /* Parse a whole program. Returns per-tool totals and an event log. */
  function analyze(text, opts) {
    opts = opts || {};
    const lines = text.split(/\r?\n/);
    const hasM6 = /(^|[^0-9.])M0*6(?![0-9])/i.test(text.replace(/\([^)]*\)/g, "").replace(/;.*$/gm, ""));
    const st = {
      unit: 1, unitSet: false, abs: true, absIJ: false, plane: 17, feedMode: 94,
      motion: 0, F: null, S: 0, pos: [0, 0, 0], tool: null, pendT: null,
      cyc: { R: null, Z: null, Q: null, P: null, initZ: null, retInit: true }
    };
    const tools = new Map();
    const warnings = [], warnCount = {};
    const events = [];          // feed segments: {tool, line, min, len}
    const retracts = [];        // safe pause points: {tool, line, kind}
    let feedLines = 0, rapidLines = 0, unknownFeed = 0, macro = false, firstWarnLines = {};
    const desc = new Map(), nums = {};
    let lastComments = [];

    function warn(key, msg, ln) {
      warnCount[key] = (warnCount[key] || 0) + 1;
      if (warnCount[key] === 1) { firstWarnLines[key] = ln; warnings.push({ key, msg, line: ln }); }
    }
    function toolRec(t) {
      const k = t === null ? "none" : String(t);
      if (!tools.has(k)) tools.set(k, { tool: k, min: 0, len: 0, nFeed: 0, calls: [], fprW: 0, fprMin: 0,
        sW: 0, fprLo: Infinity, fprHi: -Infinity, sLo: Infinity, sHi: -Infinity, firstLine: null });
      return tools.get(k);
    }
    function addFeed(ln, len, minutes) {
      const rec = toolRec(st.tool);
      if (rec.firstLine === null) rec.firstLine = ln;
      if (st.tool === null) warn("notool", "Feed moves before any tool change; their time is listed under \"No tool called\".", ln);
      if (!isFinite(minutes)) { unknownFeed++; warn("nofeed", "Feed move with no usable feed rate (F missing, zero, or spindle speed missing for G95); its time is not counted.", ln); return; }
      rec.min += minutes; rec.len += len; rec.nFeed++;
      if (st.feedMode !== 93 && st.S > 0 && st.F > 0) {
        const fpr = st.feedMode === 95 ? st.F : st.F / st.S;   // mm/rev
        rec.fprW += fpr * minutes; rec.fprMin += minutes; rec.sW += st.S * minutes;
        rec.fprLo = Math.min(rec.fprLo, fpr); rec.fprHi = Math.max(rec.fprHi, fpr);
        rec.sLo = Math.min(rec.sLo, st.S); rec.sHi = Math.max(rec.sHi, st.S);
      }
      events.push({ tool: rec.tool, line: ln, min: minutes, len });
    }
    function feedTime(len) {
      if (st.feedMode === 93) return st.F > 0 ? 1 / st.F : NaN;
      if (st.feedMode === 95) return st.F > 0 && st.S > 0 ? len / (st.F * st.S) : NaN;
      return st.F > 0 ? len / st.F : NaN;
    }
    // plane axis indices: [first, second, linear] and offset letters
    const PL = { 17: [[0, 1, 2], ["I", "J"]], 18: [[2, 0, 1], ["K", "I"]], 19: [[1, 2, 0], ["J", "K"]] };

    for (let i = 0; i < lines.length; i++) {
      const ln = i + 1;
      let raw = lines[i];
      if (/^\s*\//.test(raw)) { warn("blockdel", "Block-delete lines (starting with /) were skipped, as if block delete is on.", ln); continue; }
      const { code, comments } = stripComments(raw);
      if (comments.length) lastComments = lastComments.concat(comments).slice(-4);
      const trimmed = code.trim();
      if (!trimmed || trimmed === "%") continue;
      if (/[#\[\]]|\bO\s*<|^\s*O\d+\s*(SUB|CALL|IF|WHILE|DO|REPEAT|ENDSUB|ENDIF|ENDWHILE|RETURN)/i.test(trimmed)
        || /\b(IF|WHILE|GOTO|END\d)\b/i.test(trimmed)) {
        macro = true; warn("macro", "Program uses variables, macros or subroutine control. This checker does not run them; totals may be wrong.", ln); continue;
      }
      const { words, bad } = parseWords(code);
      if (bad.length) warn("badword", `Unrecognized text "${bad.join(" ").slice(0, 20)}" was ignored (for example polar coordinates or vendor words).`, ln);
      const w = {}; const G = []; const M = [];
      for (const [L, v] of words) {
        if (L === "G") G.push(Math.round(v * 10) / 10);
        else if (L === "M") M.push(v);
        else w[L] = v;
      }
      if (w.N !== undefined) nums[ln] = w.N;
      if (M.some(m => m === 98 || m === 97)) warn("sub", "Subprogram calls (M98 / M97) are not followed; time inside subprograms is not counted.", ln);
      if (w.N !== undefined && Object.keys(w).length === 1 && !G.length && !M.length) continue;
      if (/^\s*O\d+/i.test(trimmed) && !G.length && w.X === undefined) continue;

      // modal settings first
      for (const g of G) {
        if (g === 20) { st.unit = 25.4; st.unitSet = true; }
        else if (g === 21) { st.unit = 1; st.unitSet = true; }
        else if (g === 90) st.abs = true; else if (g === 91) st.abs = false;
        else if (g === 90.1) st.absIJ = true; else if (g === 91.1) st.absIJ = false;
        else if (g === 17 || g === 18 || g === 19) st.plane = g;
        else if (g === 93 || g === 94 || g === 95) st.feedMode = g;
        else if (g === 98) st.cyc.retInit = true; else if (g === 99) st.cyc.retInit = false;
        else if (g === 68 || g === 51 || g === 51.1) warn("xform", `G${g} (rotation, scaling or mirroring) is not applied; path lengths may differ.`, ln);
        else if (g === 41 || g === 42) warn("comp", "Cutter radius compensation (G41/G42) is ignored; lengths follow the programmed path, not the offset path.", ln);
      }
      if (w.F !== undefined) st.F = w.F * (st.feedMode === 93 ? 1 : st.unit);
      if (w.S !== undefined) st.S = w.S;
      if (w.T !== undefined) {
        st.pendT = Math.round(w.T);
        if (!hasM6 && !M.includes(6)) { st.tool = st.pendT; warn("noM6", "No M6 in the program; each T word is treated as the tool change.", ln); markCall(ln); }
      }
      if (M.includes(6)) {
        st.tool = st.pendT !== null ? st.pendT : st.tool;
        markCall(ln);
      }
      function markCall(l) {
        const rec = toolRec(st.tool); rec.calls.push({ line: l, cum: rec.min });
        retracts.push({ tool: rec.tool, line: l, cum: rec.min, kind: "tool call" });
        const k = rec.tool;
        if (!desc.has(k)) {
          const c = comments.find(x => x) || lastComments.slice().reverse().find(x => /tool|mill|drill|tap|ream|bore|chamfer|cutter|insert|T\d|D=/i.test(x));
          if (c) desc.set(k, c);
        }
      }
      if (G.includes(92)) { // set coordinates without motion
        if (w.X !== undefined) st.pos[0] = w.X * st.unit;
        if (w.Y !== undefined) st.pos[1] = w.Y * st.unit;
        if (w.Z !== undefined) st.pos[2] = w.Z * st.unit;
        continue;
      }
      if (G.some(g => g === 28 || g === 30 || g === 53 || g === 10 || g === 4 || g === 52)) continue; // non-cutting

      // motion mode
      for (const g of G) {
        if ([0, 1, 2, 3].includes(g)) st.motion = g;
        else if (g === 80) st.motion = -1;
        else if (CYCLES[g] !== undefined) { if (st.motion !== g) st.cyc.initZ = st.pos[2]; st.motion = g; }
        else if (g === 87) warn("g87", "Back boring (G87) is not supported; its time is not counted.", ln);
      }
      const hasAxis = ["X", "Y", "Z"].some(a => w[a] !== undefined);
      const hasArcWord = ["I", "J", "K", "R"].some(a => w[a] !== undefined) && (st.motion === 2 || st.motion === 3);
      const newCycle = G.some(g => CYCLES[g] !== undefined);
      if (!hasAxis && !hasArcWord && !newCycle) continue;
      if (st.motion === -1 || st.motion === null) { // axis words after G80 act as rapid positioning
        const tgt = target(); st.pos = tgt; continue;
      }

      if (CYCLES[st.motion] !== undefined) {
        if (w.R !== undefined) st.cyc.R = w.R * st.unit;
        if (w.Z !== undefined) st.cyc.Z = w.Z * st.unit;
        if (st.cyc.initZ === null) st.cyc.initZ = st.pos[2];
        const reps = Math.max(1, Math.round(w.L !== undefined ? w.L : (w.K !== undefined ? w.K : 1)));
        if (st.plane !== 17) warn("cycplane", "Canned cycles outside the XY plane (G17) are treated as if in XY.", ln);
        if (st.motion === 73 || st.motion === 83) warn("peck", "Peck drilling (G73/G83) counts one feed through the hole depth; re-feeds over the clearance distance are not counted.", ln);
        for (let k = 0; k < reps; k++) {
          // position in XY
          if (st.abs) { if (w.X !== undefined) st.pos[0] = w.X * st.unit; if (w.Y !== undefined) st.pos[1] = w.Y * st.unit; }
          else { if (w.X !== undefined) st.pos[0] += w.X * st.unit; if (w.Y !== undefined) st.pos[1] += w.Y * st.unit; }
          if (st.cyc.R === null || st.cyc.Z === null) { warn("cycRZ", "Canned cycle without R or Z; skipped.", ln); break; }
          let rLevel, zBot;
          if (st.abs) { rLevel = st.cyc.R; zBot = st.cyc.Z; }
          else { rLevel = st.cyc.initZ + st.cyc.R; zBot = rLevel + st.cyc.Z; }
          const depth = rLevel - zBot;
          if (depth <= 0) { warn("cycdepth", "Canned cycle with Z above R; skipped.", ln); break; }
          const len = depth * (FEED_OUT.has(st.motion) ? 2 : 1);
          addFeed(ln, len, feedTime(len));
          feedLines++;
          st.pos[2] = st.cyc.retInit ? st.cyc.initZ : rLevel;
        }
        continue;
      }

      const tgt = target();
      if (st.motion === 0) {
        rapidLines++;
        if (tgt[2] > st.pos[2] + 1e-6 && st.tool !== null) retracts.push({ tool: String(st.tool), line: ln, cum: toolRec(st.tool).min, kind: "retract" });
        st.pos = tgt; continue;
      }
      let len;
      if (st.motion === 1) len = Math.hypot(tgt[0] - st.pos[0], tgt[1] - st.pos[1], tgt[2] - st.pos[2]);
      else {
        const [ax, ol] = PL[st.plane];
        const p0 = [st.pos[ax[0]], st.pos[ax[1]], st.pos[ax[2]]], p1 = [tgt[ax[0]], tgt[ax[1]], tgt[ax[2]]];
        const off = [(w[ol[0]] || 0) * st.unit, (w[ol[1]] || 0) * st.unit];
        const r = w.R !== undefined ? w.R * st.unit : null;
        if (r === null && w[ol[0]] === undefined && w[ol[1]] === undefined) {
          warn("noarc", "Arc with no center (I/J/K) or radius (R) was skipped.", ln); st.pos = tgt; continue;
        }
        const a = arcLength(p0, p1, off, r, st.motion === 2, st.absIJ, w.P);
        if (a.err) { warn("arcerr:" + a.err, `Arc error: ${a.err}; move skipped.`, ln); st.pos = tgt; continue; }
        if (a.warn) warn("arcwarn", "Arc " + a.warn + "; average radius used.", ln);
        len = a.len;
      }
      if (len > EPS || st.feedMode === 93) { addFeed(ln, len, feedTime(len)); feedLines++; }
      st.pos = tgt;

      function target() {
        const t = st.pos.slice();
        ["X", "Y", "Z"].forEach((a, j) => {
          if (w[a] !== undefined) t[j] = st.abs ? w[a] * st.unit : t[j] + w[a] * st.unit;
        });
        return t;
      }
    }
    if (!st.unitSet) warnings.unshift({ key: "nounits", msg: "No G20/G21 in the program; millimetres (G21) assumed.", line: null });
    const out = [];
    for (const r of tools.values()) {
      if (r.tool === "none" && r.min === 0) continue;
      out.push({
        tool: r.tool, desc: desc.get(r.tool) || "", feedMin: r.min, feedLenMm: r.len, nFeed: r.nFeed,
        calls: r.calls, firstLine: r.firstLine,
        feedPerRev: r.fprMin > 0 ? r.fprW / r.fprMin : null, fprRange: r.fprMin > 0 ? [r.fprLo, r.fprHi] : null,
        rpm: r.fprMin > 0 ? r.sW / r.fprMin : null, rpmRange: r.fprMin > 0 ? [r.sLo, r.sHi] : null
      });
    }
    out.sort((a, b) => (a.firstLine || 1e12) - (b.firstLine || 1e12));
    for (const wv of warnings) wv.count = warnCount[wv.key] || 1;
    return { tools: out, events, retracts, warnings, nums, lines: lines.length, feedLines, rapidLines, unknownFeed, macro };
  }

  /* NASA face-mill wear model (time + settings, from docs/planner/model.json).
   * VB(t) = a + b t. Change point: a + b t + margin = limit. */
  function nasaLife(model, s) {
    const c = model.coef, steel = s.steel ? 1 : 0;
    const a = model.intercept + c.DOC * s.doc + c.feed * s.feed + c.steel * steel;
    const b = c.time + c.tD * s.doc + c.tF * s.feed + c.tS * steel;
    const mg = s.margin === "none" ? 0 : model.heldout_residual_quantiles_mm[s.margin || "q90"];
    const lim = s.limit || model.limit_mm;
    const T = b > 0 ? (lim - mg - a) / b : Infinity;
    const R = model.ranges, tolD = 0.02;
    const issues = [];
    if (s.doc < R.DOC_mm[0] * (1 - tolD) || s.doc > R.DOC_mm[1] * (1 + tolD)) issues.push(`depth of cut ${s.doc} mm is outside the tested ${R.DOC_mm[0]} to ${R.DOC_mm[1]} mm`);
    if (!(s.feed >= R.feed_mm_rev[0] * (1 - tolD) && s.feed <= R.feed_mm_rev[1] * (1 + tolD))) issues.push(`feed ${s.feed === null || !isFinite(s.feed) ? "unknown" : s.feed.toFixed(3) + " mm/rev"} is outside the tested ${R.feed_mm_rev[0]} to ${R.feed_mm_rev[1]} mm/rev`);
    if (s.vc !== null && s.vc !== undefined && isFinite(s.vc) && (s.vc < 165 || s.vc > 220)) issues.push(`cutting speed ${s.vc.toFixed(0)} m/min is outside about 165 to 220 m/min (tests ran at 826 rev/min, stated as 200 m/min)`);
    if (T > R.time_min[1]) issues.push(`estimated life ${T.toFixed(1)} min is longer than any tool life in the data (${R.time_min[1]} min)`);
    return { life: T, a, b, margin: mg, limit: lim, inRange: issues.length === 0, issues };
  }

  /* Find tool-change points for one tool.
   * events: that tool's feed segments in order; safe: its safe points; life: min per edge;
   * used0: counter at job start; parts: number of times the program runs. */
  function changePlan(toolId, ev, safe, jobMin, life, used0, parts, partsOnly) {
    parts = Math.max(1, Math.floor(parts || 1));
    const res = { changes: [], beforeStart: false, impossible: false, counterEnd: null, wastedMin: 0, partsPerEdge: null };
    if (!(life > 0) || !isFinite(life)) { res.counterEnd = used0 + jobMin * parts; return res; }
    res.partsPerEdge = jobMin > 0 ? Math.floor(life / jobMin + 1e-9) : null;
    let counter0 = used0;
    if (used0 >= life - 1e-9) { res.beforeStart = true; res.wastedMin += Math.max(0, life - used0); counter0 = 0; }
    // cumulative positions over repeated runs of the program
    const segs = [], pts = [{ cum: 0, line: null, part: 1, kind: "job start" }];
    for (let p = 0; p < parts; p++) {
      const base = p * jobMin;
      if (p > 0) pts.push({ cum: base, line: null, part: p + 1, kind: "between parts" });
      for (const sp of safe) pts.push({ cum: base + sp.cum, line: sp.line, part: p + 1, kind: sp.kind });
      let c = 0;
      for (const e of ev) { segs.push({ s: base + c, e: base + c + e.min, line: e.line, part: p + 1 }); c += e.min; }
    }
    const total = jobMin * parts;
    let lastChange = 0, startCounter = counter0, guard = 0;
    while (guard++ < 10000) {
      const cross = lastChange + (life - startCounter);
      if (cross >= total - 1e-9) break;
      const seg = segs.find(s => s.e > cross + 1e-12) || segs[segs.length - 1];
      // latest safe point after the last change and at or before the crossing;
      // the last change point itself is allowed only if the edge has already cut there
      const lo = startCounter > 1e-9 ? lastChange - 1e-9 : lastChange + 1e-9;
      let cand = pts.filter(p => p.cum >= lo && p.cum <= cross + 1e-9);
      if (partsOnly) { const pc = cand.filter(p => p.kind === "between parts" || p.kind === "job start"); if (pc.length) cand = pc; }
      const pref = cand.length ? cand.reduce((b, p) => (p.cum > b.cum + 1e-9 || (Math.abs(p.cum - b.cum) < 1e-9 && rank(p) > rank(b)) ? p : b)) : null;
      if (!pref) {
        res.impossible = true;
        res.changes.push({ crossLine: seg.line, crossPart: seg.part, at: null, cumAt: cross, counterAt: life });
        lastChange = cross; startCounter = 0; continue;
      }
      const counterAt = startCounter + (pref.cum - lastChange);
      res.changes.push({ crossLine: seg.line, crossPart: seg.part, at: pref, cumAt: pref.cum, counterAt });
      res.wastedMin += life - counterAt;
      lastChange = pref.cum; startCounter = 0;
    }
    res.counterEnd = startCounter + (total - lastChange);
    return res;
    function rank(p) { return p.kind === "between parts" || p.kind === "job start" ? 3 : p.kind === "tool call" ? 2 : 1; }
  }

  /* Full check: per tool settings -> status rows for the setup sheet. */
  function check(parsed, settings, model) {
    const rows = [];
    for (const t of parsed.tools) {
      const s = settings[t.tool] || { basis: "none" };
      const ev = parsed.events.filter(e => e.tool === t.tool);
      const safe = parsed.retracts.filter(r => r.tool === t.tool);
      let life = null, lifeInfo = null, basis = s.basis;
      if (s.basis === "nasa" && model) {
        const vc = s.diam && t.rpm ? Math.PI * s.diam * t.rpm / 1000 : null;
        lifeInfo = nasaLife(model, { doc: s.doc, feed: t.feedPerRev, steel: s.steel, margin: s.margin, limit: s.vb, vc });
        // rounded down to 0.1 min so the plan matches the value set on the controller
        life = lifeInfo.inRange ? Math.floor(lifeInfo.life * 10 + 1e-9) / 10 : null;
      } else if (s.basis === "user" && s.life > 0) life = s.life;
      const used0 = Math.max(0, s.used || 0), parts = Math.max(1, Math.floor(s.parts || 1));
      const plan = changePlan(t.tool, ev, safe, t.feedMin, life, used0, parts, s.partsOnly !== false);
      let status;
      if (life === null) status = basis === "nasa" ? "outside" : "nolimit";
      else if (plan.impossible) status = "impossible";
      else if (plan.beforeStart || plan.changes.length) status = "change";
      else if (plan.counterEnd > 0.9 * life) status = "close";
      else status = "ok";
      rows.push({ ...t, settings: s, life, lifeInfo, used0, parts, plan, status });
    }
    return rows;
  }

  const api = { analyze, arcLength, nasaLife, changePlan, check, stripComments, parseWords };
  if (typeof module !== "undefined" && module.exports) module.exports = api; else root.GCodeLife = api;
})(typeof window !== "undefined" ? window : this);
