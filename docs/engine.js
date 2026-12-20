// Tool-change advisor replay engine (same logic as advisor.py; checked against it in tests).
// Works in the browser (window.Advisor) and in Node (module.exports).
(function (root) {
  const LIMIT = { L: 11000, M: 12000, H: 13000 }; // overstrain limit, min*N*m (UCI)
  const ADD = { L: 2, M: 3, H: 5 };               // wear added per process, min (UCI)
  const MIN_LIFE = 198;                           // shortest completed tool life in the log, min

  // policy: "recorded" | "advisor" | "fixed"
  function replay(D, policy, opt) {
    opt = opt || {};
    const n = D.type.length;
    let cut = 0;
    for (let i = 0; i < n; i++) cut += ADD[D.type[i]];

    if (policy === "recorded") {
      let tools = 1, osf = 0, twf = 0, all = 0;
      const wear = D.wear.slice(), events = [];
      for (let i = 0; i < n; i++) {
        if (i > 0 && D.wear[i] < D.wear[i - 1]) tools++;
        const o = D.osf[i] === "1", t = D.twf[i] === "1";
        osf += o; twf += t;
        if (o || t || D.fixed[i] === "1") all++;
        if (o) events.push({ i, kind: "OSF" });
        if (t) events.push({ i, kind: "TWF" });
      }
      return { policy, tools, cut, per10k: 1e4 * tools / cut, osf, twf, toolFail: countToolRows(D),
               all, alertsStrain: 0, alertsCap: 0, wear, events, orders: [] };
    }

    const sf = opt.sf == null ? 0.9 : opt.sf;
    const cap = policy === "fixed" ? opt.interval : (opt.cap == null ? 195 : opt.cap);
    if (!(cap < MIN_LIFE)) throw new Error("cap must be below 198 min");

    let w = 0, tools = 1, osf = 0, all = 0, aS = 0, aC = 0;
    const wear = new Array(n), events = [], orders = [];
    for (let i = 0; i < n; i++) {
      const t = D.type[i], T = D.torque[i];
      let reason = null;
      if (w + ADD[t] > cap) reason = "WEAR_CAP";
      else if (policy === "advisor" && w * T >= sf * LIMIT[t]) reason = "STRAIN";
      if (reason) {
        orders.push({ i, tool: tools, reason, wear: w, torque: T, type: t,
                      pct: Math.round(1000 * w * T / LIMIT[t]) / 10 });
        reason === "STRAIN" ? aS++ : aC++;
        w = 0; tools++;
      }
      wear[i] = w;
      const o = w * T > LIMIT[t];
      if (o) { osf++; events.push({ i, kind: "OSF" }); }
      if (o || D.fixed[i] === "1") all++;
      w += ADD[t];
    }
    return { policy, tools, cut, per10k: 1e4 * tools / cut, osf, twf: 0, toolFail: osf,
             all, alertsStrain: aS, alertsCap: aC, wear, events, orders };
  }

  function countToolRows(D) {
    let c = 0;
    for (let i = 0; i < D.type.length; i++) if (D.osf[i] === "1" || D.twf[i] === "1") c++;
    return c;
  }

  const api = { replay, LIMIT, ADD, MIN_LIFE };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.Advisor = api;
})(typeof window !== "undefined" ? window : this);
