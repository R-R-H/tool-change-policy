"""
Condition-based vs. scheduled tool replacement on a real CNC face mill
======================================================================

Data: NASA Ames / UC Berkeley milling data set (Goebel & Agogino), mill.mat.
16 cases (tool lives) on a Matsuura MC-510V, 70 mm face mill with KC710 inserts,
flank wear VB measured under a microscope between runs, plus spindle motor
current, vibration and acoustic emission (RMS, 250 Hz).

Question: under what cost conditions does condition-based tool replacement
(sensors, or a wear model) beat replacing on a schedule, given real tool-life
scatter and the sensors available?

Usage:  python mill_study.py path/to/mill.mat
Writes: outputs/*.csv, outputs/summary.txt, figures/*.png (next to this script)
Requires: numpy, pandas, scipy, scikit-learn, matplotlib
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import scipy.io as sio
from scipy.stats import spearmanr
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
OUT, FIG = HERE / "outputs", HERE / "figures"
SIG = ["smcAC", "smcDC", "vib_table", "vib_spindle", "AE_table", "AE_spindle"]
SENS = ["smcDC_mean", "smcAC_std", "AE_table_mean", "AE_spindle_mean"]
LIMIT = 0.30          # mm flank wear, tool-life criterion
TRIGGERS = np.round(np.arange(0.12, 0.305, 0.02), 2)
FRACTIONS = np.round(np.arange(0.40, 1.21, 0.05), 2)   # scheduled: share of replicate tool's life
RATIOS = np.round(np.logspace(0, 2, 25), 3)            # failure cost / tool cost, 1 to 100
SEED = 7                                               # resampling seed
# every setting was run twice with a second set of inserts (Readme): the "twin" tool
TWIN = {1: 9, 9: 1, 2: 12, 12: 2, 3: 11, 11: 3, 4: 10, 10: 4, 5: 16, 16: 5,
        6: 15, 15: 6, 7: 13, 13: 7, 8: 14, 14: 8}
lines = []
log = lambda *a: lines.append(" ".join(str(x) for x in a))


# ---------------------------------------------------------------- 1. load
def load(path):
    mill = sio.loadmat(path, squeeze_me=True, struct_as_record=False)["mill"]
    recs, bad = [], []
    for k, x in enumerate(mill):
        sig = {s: np.asarray(getattr(x, s), float) for s in SIG}
        mx = max(np.nanmax(np.abs(v)) for v in sig.values())
        if mx > 50 or not all(np.isfinite(v).all() for v in sig.values()):
            bad.append((k, int(x.case), int(x.run), float(mx)))
        dc = sig["smcDC"]
        lo, hi = np.percentile(dc, 5), np.percentile(dc, 95)
        cut = dc > lo + 0.5 * (hi - lo)          # steady-cut samples
        vb = np.float64(x.VB) if np.size(x.VB) else np.nan
        r = {"idx": k, "case": int(x.case), "run": int(x.run), "VB": float(vb),
             "time": float(x.time), "DOC": float(x.DOC), "feed": float(x.feed),
             "material": int(x.material)}
        for s in SIG:
            r[s + "_mean"] = sig[s][cut].mean()
            r[s + "_std"] = sig[s][cut].std()
        recs.append(r)
    return pd.DataFrame(recs), bad


def cross(t, v, lim=LIMIT):
    """Time at which v first reaches lim, by linear interpolation between runs."""
    i = np.where(v >= lim)[0]
    if not len(i):
        return np.nan
    i = i[0]
    if i == 0:
        return t[0]
    return t[i - 1] + (lim - v[i - 1]) * (t[i] - t[i - 1]) / (v[i] - v[i - 1])


# ---------------------------------------------------------------- main
def main(path):
    OUT.mkdir(exist_ok=True); FIG.mkdir(exist_ok=True)
    F, bad = load(path)
    log("RUNS", len(F), "| tools (cases)", F.case.nunique(), "| VB measured", int(F.VB.notna().sum()))
    log("CORRUPTED RUNS REMOVED (idx, case, run, max |value|):", bad)

    G = F[~F.idx.isin([b[0] for b in bad])].copy().sort_values(["case", "run"])
    # within-tool rank correlation of each feature with wear
    L0 = G.dropna(subset=["VB"])
    cor = {}
    for f in [s + "_mean" for s in SIG] + [s + "_std" for s in SIG]:
        rh = [spearmanr(g[f], g.VB).statistic for _, g in L0.groupby("case") if len(g) >= 5]
        cor[f] = (np.nanmedian(rh), len(rh))
    log("\nWITHIN-TOOL SPEARMAN WITH VB (median, tools):")
    for f, (r, n) in sorted(cor.items(), key=lambda kv: -kv[1][0]):
        log(f"  {f:18s} {r:6.2f}  ({n})")

    for s in SENS:
        G[s + "_r"] = G[s] / G.groupby("case")[s].transform("first")   # change since fresh insert
    G["steel"] = (G.material == 2).astype(int)
    L = G.dropna(subset=["VB"]).copy()
    L = L.assign(tD=L.time * L.DOC, tF=L.time * L.feed, tS=L.time * L.steel)
    setB = ["time", "DOC", "feed", "steel", "tD", "tF", "tS"]
    setC = [s + "_r" for s in SENS] + ["DOC", "feed", "steel"]
    setE = setB + [s + "_r" for s in SENS]
    cases = [c for c in sorted(L.case.unique()) if (L.case == c).sum() >= 3]
    log("\nTOOLS SCORED:", cases)

    def twin_pred(c, t):
        g = L[L.case == TWIN[c]].sort_values("time")
        if len(g) < 2:
            return np.full(len(t), np.nan)
        x, y = g.time.values, g.VB.values
        slope = (y[-1] - y[-2]) / max(x[-1] - x[-2], 1e-9)
        return np.where(t > x[-1], y[-1] + slope * (t - x[-1]), np.interp(t, x, y))

    P = []
    for c in cases:  # leave one tool out
        tr, te = L[L.case != c], L[L.case == c]
        o = te[["case", "run", "time", "VB"]].copy()
        o["A_twin"] = twin_pred(c, te.time.values)
        for name, cols in (("B_time", setB), ("C_sensor", setC), ("E_time_sensor", setE)):
            m = make_pipeline(StandardScaler(), Ridge(alpha=1.0)).fit(tr[cols], tr.VB)
            o[name] = m.predict(te[cols])
        P.append(o)
    P = pd.concat(P).sort_values(["case", "time"])
    P.to_csv(OUT / "loto_predictions.csv", index=False)
    M = ["A_twin", "B_time", "C_sensor", "E_time_sensor"]
    log("\nWEAR ESTIMATE ERROR, leave-one-tool-out (mm):")
    for m in M:
        e = (P[m] - P.VB).abs()
        log(f"  {m:14s} MAE {e.mean():.3f}  median {e.median():.3f}  n {int(e.notna().sum())}")

    # ------------------------------------------------ 2. tool lives
    life = {c: cross(g.time.values, g.VB.values) for c, g in P.groupby("case")}
    log("\nTOOL LIFE TO 0.30 mm (min):", {c: round(v, 1) for c, v in life.items()})
    pairs = [(a, b) for a, b in TWIN.items() if a < b and a in life and b in life]
    log("TWIN-TOOL LIFE DIFFERENCE (% of pair mean):",
        [(a, b, round(abs(life[a] - life[b]) / np.mean([life[a], life[b]]) * 100)) for a, b in pairs])
    gap = P.groupby("case").time.diff().dropna()
    log("MINUTES BETWEEN WEAR MEASUREMENTS: median", gap.median(), "range", gap.min(), gap.max())

    # ------------------------------------------------ 3. decisions
    # A change is called at the first measured run where the policy says so.
    # good minutes = minutes cut before the change, or before the true 0.30 mm crossing if late.
    tools = [c for c in cases if not np.isnan(life[c]) and P.loc[P.case == c, "A_twin"].notna().any()]
    log("TOOLS IN DECISION AND COST ANALYSIS (all have a twin):", tools)

    def decide(rule):
        rows = []
        for c in tools:
            g = P[P.case == c]
            t = g.time.values
            call = rule(c, g, t)
            late = call > life[c]
            rows.append((c, call, life[c], late, min(call, life[c])))
        return pd.DataFrame(rows, columns=["case", "call", "life", "late", "good_min"])

    def first_at(t, flag):
        i = np.where(flag)[0]
        return t[i[0]] if len(i) else t[-1]

    pol = []   # (policy family, setting, decision table)
    pol.append(("reactive (run to the wear limit)", np.nan,
                decide(lambda c, g, t: first_at(t, g.VB.values >= LIMIT))))
    for k in FRACTIONS:
        pol.append(("scheduled (share of replicate tool's life)", k,
                    decide(lambda c, g, t, k=k: first_at(t, t >= k * life[TWIN[c]]))))
    for name, m in (("model: time + settings", "B_time"), ("condition: sensors only", "C_sensor"),
                    ("condition: time + settings + sensors", "E_time_sensor")):
        for trig in TRIGGERS:
            pol.append((name, trig, decide(lambda c, g, t, m=m, trig=trig: first_at(t, g[m].values >= trig))))

    summ = []
    for fam, s, d in pol:
        early = d[~d.late]
        summ.append({"policy": fam, "setting": s, "tools": len(d), "late": int(d.late.sum()),
                     "good_min": d.good_min.sum(),
                     "mean_lost_life_pct": 100 * ((early.life - early.call) / early.life).mean() if len(early) else 0.0})
    S = pd.DataFrame(summ)
    S.round(3).to_csv(OUT / "decision_sweep.csv", index=False)
    log("\nZERO-LATE SETTING WITH LEAST LOST LIFE, per policy:")
    for fam, g in S.groupby("policy", sort=False):
        z = g[g.late == 0]
        log(f"  {fam:38s}", z.sort_values("mean_lost_life_pct").iloc[0][["setting", "mean_lost_life_pct"]].round(2).to_dict()
            if len(z) else "never reaches zero late changes")

    # ------------------------------------------------ 4. cost sensitivity
    # Cost per good cutting minute, in units of one tool change (insert + changeover):
    #   (number of tools + r x number of late changes) / good minutes,  r = C_failure / C_tool.
    # Each policy family is given its best setting at each r (tuned on the same tools: optimistic for all).
    S["n"] = S.tools
    rows = []
    for r in RATIOS:
        for fam, g in S.groupby("policy", sort=False):
            cost = (g.n + r * g.late) / g.good_min
            j = cost.idxmin()
            rows.append({"ratio": r, "policy": fam, "cost_per_good_min": cost[j],
                         "best_setting": g.setting[j], "late": int(g.late[j])})
    C = pd.DataFrame(rows)
    C.round(5).to_csv(OUT / "cost_sensitivity.csv", index=False)
    piv = C.pivot(index="ratio", columns="policy", values="cost_per_good_min")
    best = piv.idxmin(axis=1)
    log("\nCHEAPEST POLICY BY COST RATIO (failure cost / tool cost):")
    prev = None
    for r, b in best.items():
        if b != prev:
            log(f"  from r = {r:7.2f}: {b}")
            prev = b
    re, sc = piv["reactive (run to the wear limit)"], piv["scheduled (share of replicate tool's life)"]
    be = next((r for r in piv.index if sc[r] < re[r]), None)
    log("SCHEDULED BEATS REACTIVE FROM r =", be)
    for fam in ["condition: sensors only", "condition: time + settings + sensors", "model: time + settings"]:
        win = [r for r in piv.index if piv.loc[r, fam] < sc[r] - 1e-12]
        log(f"RATIOS WHERE '{fam}' BEATS SCHEDULED:", [round(x, 2) for x in win] if win else "none")
    for r in (1.0, 10.0, 100.0):
        rr = piv.index[np.argmin(abs(piv.index - r))]
        log(f"  r = {rr:6.2f}:", {k: round(v * 1000, 2) for k, v in piv.loc[rr].items()}, "(cost per 1000 good min, tool units)")

    # Honest version: choose each policy's setting on 13 tools, apply it to the 14th (leave-one-tool-out).
    tabs = {}
    for fam, s, d in pol:
        tabs.setdefault(fam, []).append((s, d.set_index("case")))
    rows = []
    for r in RATIOS:
        for fam, opts in tabs.items():
            n_t = n_late = good = 0
            for c in tools:
                def cost_wo(d):
                    o = d.drop(index=c)
                    return (len(o) + r * o.late.sum()) / o.good_min.sum()
                s_best, d_best = min(opts, key=lambda sd: cost_wo(sd[1]))
                row = d_best.loc[c]
                n_t += 1; n_late += int(row.late); good += row.good_min
            rows.append({"ratio": r, "policy": fam, "cost_per_good_min": (n_t + r * n_late) / good, "late": n_late})
    H = pd.DataFrame(rows)
    H.round(5).to_csv(OUT / "cost_sensitivity_held_out.csv", index=False)
    hp = H.pivot(index="ratio", columns="policy", values="cost_per_good_min")
    hb = hp.idxmin(axis=1)
    log("\nHELD-OUT (setting chosen on the other 13 tools) CHEAPEST POLICY BY COST RATIO:")
    prev = None
    for r, b in hb.items():
        if b != prev:
            log(f"  from r = {r:7.2f}: {b}")
            prev = b
    for r in (1.0, 10.0, 100.0):
        rr = hp.index[np.argmin(abs(hp.index - r))]
        log(f"  r = {rr:6.2f}:", {k: round(v * 1000, 2) for k, v in hp.loc[rr].items()},
            "| late:", H[H.ratio == rr].set_index("policy").late.to_dict())

    # ------------------------------------------------ 5. uncertainty: resample the tools
    # Draw 14 tools with replacement, redo the held-out setting choice inside each draw
    # (leaving out every copy of the scored tool), and record which policy is cheapest.
    # The wear models are not refit inside each draw; their leave-one-tool-out predictions are reused.
    fams = list(tabs)
    late = {f: np.array([[int(d.loc[c].late) for c in tools] for s, d in tabs[f]]) for f in fams}
    good = {f: np.array([[float(d.loc[c].good_min) for c in tools] for s, d in tabs[f]]) for f in fams}
    rng = np.random.default_rng(SEED)
    B, T = 2000, len(tools)
    win = np.zeros((B, len(RATIOS)), dtype=int)
    cost_b = {f: np.zeros((B, len(RATIOS))) for f in fams}
    for b in range(B):
        w = np.bincount(rng.integers(0, T, T), minlength=T).astype(float)
        on = w > 0
        for k, r in enumerate(RATIOS):
            for f in fams:
                Lt, Gt = late[f], good[f]
                N, Ls, Gs = w.sum(), (Lt * w).sum(1), (Gt * w).sum(1)
                # cost of each option with every copy of tool c left out: options x tools
                cw = (N - w + r * (Ls[:, None] - Lt * w)) / (Gs[:, None] - Gt * w)
                pick = cw.argmin(0)
                lt, gt = Lt[pick, np.arange(T)], Gt[pick, np.arange(T)]
                cost_b[f][b, k] = (w[on] * (1 + r * lt[on])).sum() / (w[on] * gt[on]).sum()
            win[b, k] = int(np.argmin([cost_b[f][b, k] for f in fams]))
    share = pd.DataFrame({f: (win == i).mean(0) for i, f in enumerate(fams)}, index=RATIOS)
    share.index.name = "ratio"
    share.round(4).to_csv(OUT / "bootstrap_cheapest_share.csv")
    m_name, s_name = "model: time + settings", "scheduled (share of replicate tool's life)"
    log(f"\nRESAMPLING ({B} draws of {T} tools, seed {SEED}): share of draws where each policy is cheapest")
    for r in (1.0, 3.162, 10.0, 100.0):
        k = int(np.argmin(abs(RATIOS - r)))
        log(f"  r = {RATIOS[k]:6.2f}:", {f: round(share.iloc[k][f], 3) for f in fams})
    # break-even: smallest ratio from which the time + settings model is cheapest at every larger ratio in the grid
    be = []
    for b in range(B):
        ok = (win[b] == fams.index(m_name))
        idx = next((k for k in range(len(RATIOS)) if ok[k:].all()), None)
        be.append(RATIOS[idx] if idx is not None else np.nan)
    be = np.array(be)
    log(f"  break-even ratio for the time + settings model: found in {np.isfinite(be).mean():.3f} of draws; "
        f"median {np.nanmedian(be):.2f}, 10th to 90th percentile {np.nanpercentile(be, 10):.2f} to {np.nanpercentile(be, 90):.2f}")
    k10 = int(np.argmin(abs(RATIOS - 10.0)))
    rel = cost_b[m_name][:, k10] / cost_b[s_name][:, k10]
    log(f"  at r = 10, model cost / replicate-schedule cost: median {np.median(rel):.3f}, "
        f"10th to 90th percentile {np.percentile(rel, 10):.3f} to {np.percentile(rel, 90):.3f}; model cheaper in {np.mean(rel < 1):.3f} of draws")

    figures(P, L, S, hp, share)
    (OUT / "summary.txt").write_text("\n".join(lines))
    return lines


# ---------------------------------------------------------------- figures
COL = {"reactive (run to the wear limit)": "#8C8C8C", "scheduled (share of replicate tool's life)": "#222222",
       "model: time + settings": "#1f7a55", "condition: sensors only": "#C8553D",
       "condition: time + settings + sensors": "#4C78A8"}


def figures(P, L, S, piv, share=None):
    plt.rcParams.update({"font.size": 9, "axes.titlesize": 9, "axes.labelsize": 9, "legend.fontsize": 7.5,
                         "xtick.labelsize": 7, "ytick.labelsize": 7, "axes.spines.top": False,
                         "axes.spines.right": False, "axes.titlelocation": "left", "legend.frameon": False,
                         "savefig.dpi": 300, "savefig.bbox": "tight"})
    # Fig 1: wear curves + decision trade-off
    fig, (a, b) = plt.subplots(1, 2, figsize=(7.2, 3.0)); fig.subplots_adjust(wspace=0.35)
    for c, g in L.sort_values("time").groupby("case"):
        if (L.case == c).sum() < 3:
            continue
        steel = g.material.iloc[0] == 2
        a.plot(g.time, g.VB, color="#C8553D" if steel else "#4C78A8", ls="--" if steel else "-",
               lw=1.2, marker="o", ms=2.2, alpha=.85)
    a.axhline(LIMIT, color="#222222", lw=1, ls=":")
    a.text(106, 0.22, "wear limit 0.30 mm", ha="right", va="top", fontsize=8)
    a.text(70, 0.95, "steel (dashed)", color="#C8553D", fontsize=8)
    a.text(70, 0.82, "cast iron (solid)", color="#4C78A8", fontsize=8)
    a.set_xlabel("Cutting time (min)"); a.set_ylabel("Flank wear VB (mm)")
    a.set_title("a  Real tool lives vary 15x with settings"); a.margins(0.04)
    for fam in ["scheduled (share of replicate tool's life)", "model: time + settings",
                "condition: time + settings + sensors", "condition: sensors only"]:
        g = S[S.policy == fam].sort_values("setting")
        b.plot(g.mean_lost_life_pct, g.late, marker="o", ms=3, lw=1.4, color=COL[fam], label=fam)
    b.set_xlabel("Tool life thrown away by early changes (%)")
    b.set_ylabel(f"Late changes (of {int(S.tools.iloc[0])} tools)")
    b.set_title("b  Every policy trades late changes for lost life")
    b.invert_xaxis(); b.set_ylim(-0.6, 15); b.legend(loc="upper left")
    fig.savefig(FIG / "fig_mill_wear_and_tradeoff.png"); plt.close(fig)

    # Fig 2: cost sensitivity
    fig, ax = plt.subplots(figsize=(7.2, 3.2))
    for fam in piv.columns:
        ax.plot(piv.index, piv[fam] * 1000, lw=1.8 if "scheduled" in fam else 1.3, color=COL[fam], label=fam)
    ax.set_xscale("log"); ax.set_xticks([1, 2, 5, 10, 20, 50, 100]); ax.set_xticklabels(["1", "2", "5", "10", "20", "50", "100"])
    ax.set_yscale("log"); ax.set_yticks([50, 100, 200, 500, 1000, 2000]); ax.set_yticklabels(["50", "100", "200", "500", "1k", "2k"])
    ax.set_xlabel("Cost of one late change (failure) ÷ cost of one tool change")
    ax.set_ylabel("Cost per 1,000 good cutting min\n(in tool changes)")
    ax.set_title("Running to the limit is always costliest; which planned policy wins turns on single late changes\n"
                 "(each policy's setting chosen on 13 tools, scored on the 14th)")
    ax.legend(loc="upper left"); ax.margins(x=0.02)
    fig.savefig(FIG / "fig_mill_cost_sensitivity.png"); plt.close(fig)

    # Fig 3: how often each policy is cheapest when the tools are resampled
    if share is not None:
        fig, ax = plt.subplots(figsize=(7.2, 3.0))
        for fam in share.columns:
            ax.plot(share.index, 100 * share[fam], lw=1.8 if fam.startswith("model") else 1.3,
                    color=COL[fam], label=fam)
        ax.set_xscale("log"); ax.set_xticks([1, 2, 5, 10, 20, 50, 100]); ax.set_xticklabels(["1", "2", "5", "10", "20", "50", "100"])
        ax.set_ylim(-3, 103)
        ax.set_xlabel("Cost of one late change (failure) ÷ cost of one tool change")
        ax.set_ylabel("Resampled tool sets where\nthis policy is cheapest (%)")
        ax.set_title("How robust is the winner? 2,000 resampled sets of the 14 tools")
        ax.legend(loc="center left", bbox_to_anchor=(1.01, 0.5))
        fig.savefig(FIG / "fig_mill_resampling.png"); plt.close(fig)


if __name__ == "__main__":
    print("\n".join(main(sys.argv[1] if len(sys.argv) > 1 else HERE / "data" / "mill.mat")))
