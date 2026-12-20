"""
Tool Replacement Policy Investigation: AI4I 2020 Predictive Maintenance Dataset
===============================================================================

Engineering question
--------------------
For the milling process represented in the AI4I 2020 dataset, should cutting
tools be replaced at one fixed wear interval, or by a load-adjusted rule that
depends on spindle torque and product type? Which rule removes the most
tool-related failures (tool wear failure TWF + overstrain failure OSF) for the
least sacrificed tool life?

Usage
-----
    python ai4i_study/analysis.py [path/to/ai4i2020.csv]

Outputs (written next to this script)
-------------------------------------
    figures/fig1_failure_modes.png
    figures/fig2_overstrain_boundary.png
    figures/fig3_policy_tradeoff.png
    outputs/boundaries.csv          failure-boundary estimates by product type
    outputs/policy_comparison.csv   policy results, full data and held-out test
    outputs/fixed_interval_sweep.csv
    outputs/summary.txt             every number quoted in the report

Requires: Python 3.8+, pandas, numpy, matplotlib.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
FIG = HERE / "figures"
OUT = HERE / "outputs"
FAIL_MODES = ["TWF", "HDF", "PWF", "OSF", "RNF"]
TYPES = ["L", "M", "H"]
SAFETY_FACTOR = 0.90  # engineering choice, tested in a sensitivity sweep
SEED = 42

# Plain matplotlib styling (page width figures, 7-9 pt type)
plt.rcParams.update({
    "font.size": 9, "axes.labelsize": 9, "axes.titlesize": 9,
    "legend.fontsize": 8, "xtick.labelsize": 7, "ytick.labelsize": 7,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.titlelocation": "left", "legend.frameon": False,
    "savefig.dpi": 300, "savefig.bbox": "tight",
})
C_TOOL = "#C8553D"   # tool-related failures (the focus)
C_OTHER = "#8C8C8C"  # other failures / context
C_OK = "#4C78A8"     # non-failing operating points


# ---------------------------------------------------------------------------
# 1. Load and clean
# ---------------------------------------------------------------------------
def load(path):
    df = pd.read_csv(path)
    df = df.rename(columns={
        "Air temperature [K]": "T_air_K",
        "Process temperature [K]": "T_proc_K",
        "Rotational speed [rpm]": "rpm",
        "Torque [Nm]": "torque_Nm",
        "Tool wear [min]": "wear_min",
        "Machine failure": "failure",
    })
    checks = {
        "rows": len(df),
        "missing_values": int(df.isna().sum().sum()),
        "duplicate_rows": int(df.duplicated().sum()),
        "product_id_matches_type": bool((df["Product ID"].str[0] == df["Type"]).all()),
        # label consistency: failure flag vs. failure-mode flags
        "failures_with_no_mode": int(((df.failure == 1) & (df[FAIL_MODES].max(axis=1) == 0)).sum()),
        "mode_flag_without_failure": int(((df.failure == 0) & (df[FAIL_MODES].max(axis=1) == 1)).sum()),
    }
    return df, checks


# ---------------------------------------------------------------------------
# 2. Engineering features
# ---------------------------------------------------------------------------
def add_features(df):
    # Angular speed: omega [rad/s] = rpm * 2*pi / 60
    df["omega_rad_s"] = df.rpm * 2 * np.pi / 60
    # Mechanical shaft power: P [W] = T [N m] * omega [rad/s]
    df["power_W"] = df.torque_Nm * df.omega_rad_s
    # Cumulative strain load on the tool: wear [min] x torque [N m]
    # (a load-time product: how long the edge has cut, times how hard)
    df["strain_minNm"] = df.wear_min * df.torque_Nm
    # Temperature rise available for heat rejection: dT = T_process - T_air
    df["dT_K"] = df.T_proc_K - df.T_air_K
    # Tool-related failure = tool wear failure OR overstrain failure
    df["tool_fail"] = ((df.TWF == 1) | (df.OSF == 1)).astype(int)
    return df


# ---------------------------------------------------------------------------
# 3. Failure boundaries (estimated from data, not assumed)
# ---------------------------------------------------------------------------
def boundaries(df):
    """For each product type, bracket the overstrain limit between the highest
    strain seen WITHOUT an OSF and the lowest strain seen WITH one.
    The true limit lies inside that bracket; its width is the uncertainty."""
    rows = []
    for t in TYPES:
        s = df[df.Type == t]
        safe_max = s.loc[s.OSF == 0, "strain_minNm"].max()
        fail_min = s.loc[s.OSF == 1, "strain_minNm"].min()
        rows.append({"Type": t, "n_rows": len(s), "n_OSF": int(s.OSF.sum()),
                     "max_strain_no_OSF": round(safe_max, 1),
                     "min_strain_with_OSF": round(fail_min, 1),
                     "bracket_width": round(fail_min - safe_max, 1)})
    b = pd.DataFrame(rows).set_index("Type")
    twf = {"min_wear_TWF": int(df.loc[df.TWF == 1, "wear_min"].min()),
           "max_wear_TWF": int(df.loc[df.TWF == 1, "wear_min"].max())}
    return b, twf


# ---------------------------------------------------------------------------
# 4. Policy evaluation
# ---------------------------------------------------------------------------
def evaluate(df, limit):
    """limit: per-row tool replacement wear limit [min].
    Counterfactual rule: a failure observed at wear > limit is counted as
    avoided, because under the policy the tool would already have been
    replaced. Conditions (torque, speed, temperature) are assumed unchanged.
    Tool consumption: tools per 10,000 cutting minutes = 10,000 * mean(1/limit)."""
    limit = np.asarray(limit, dtype=float)
    beyond = df.wear_min.values > limit
    tf = df.tool_fail.values == 1
    n_tool = tf.sum()
    avoided = (tf & beyond).sum()
    return {
        "tool_failures_baseline": int(n_tool),
        "tool_failures_avoided": int(avoided),
        "pct_tool_failures_avoided": 100 * avoided / n_tool if n_tool else np.nan,
        "tool_failures_remaining": int(n_tool - avoided),
        # a row whose tool failure is avoided still fails if it also has a heat or power failure
        "all_failures_remaining": int(df.failure.sum() - (tf & beyond & (df.failure.values == 1)
                                                          & (df.HDF.values == 0) & (df.PWF.values == 0)).sum()),
        "tools_per_10k_min": 10_000 * np.mean(1 / limit),
        "mean_planned_life_min": float(np.mean(limit)),
    }


def load_adjusted_limit(df, strain_limit, twf_cap, sf=SAFETY_FACTOR):
    """Replace the tool at whichever comes first:
       (a) the wear-out cap for TWF, or
       (b) the wear at which wear x torque reaches sf x the overstrain limit
           for that product type:  wear_max = sf * S_lim[type] / torque."""
    s_lim = df.Type.map(strain_limit).values
    return np.minimum(twf_cap, sf * s_lim / df.torque_Nm.values)


def stratified_split(df, frac_test=0.30, seed=SEED):
    rng = np.random.default_rng(seed)
    test_idx = []
    for _, g in df.groupby(["Type", "tool_fail"]):
        k = int(round(len(g) * frac_test))
        test_idx.extend(rng.choice(g.index.values, size=k, replace=False))
    test = df.loc[sorted(test_idx)]
    return df.drop(test.index), test


# ---------------------------------------------------------------------------
# 5. Figures
# ---------------------------------------------------------------------------
def fig_failure_modes(df):
    counts = df[FAIL_MODES].sum().sort_values()
    names = {"TWF": "Tool wear (TWF)", "OSF": "Overstrain (OSF)",
             "HDF": "Heat dissipation (HDF)", "PWF": "Power (PWF)",
             "RNF": "Random (RNF)"}
    fig, ax = plt.subplots(figsize=(7.2, 2.4))
    colors = [C_TOOL if m in ("TWF", "OSF") else C_OTHER for m in counts.index]
    hatches = ["" if m in ("TWF", "OSF") else "///" for m in counts.index]
    bars = ax.barh([names[m] for m in counts.index], counts.values, color=colors,
                   edgecolor="white")
    for b, h in zip(bars, hatches):
        b.set_hatch(h)
    for i, v in enumerate(counts.values):
        ax.text(v + 1.5, i, str(int(v)), va="center", fontsize=8)
    ax.set_xlabel("Rows flagged with this failure mode (n = 10k operating snapshots)")
    n_tool, n_fail = int(df.tool_fail.sum()), int(df.failure.sum())
    ax.set_title(f"Overstrain and tool wear, both set by tool change timing, "
                 f"cause {n_tool} of {n_fail} failures")
    ax.set_xlim(0, counts.max() * 1.12)
    ax.text(0.99, 0.05, "solid = tool-related\nhatched = other modes",
            transform=ax.transAxes, ha="right", va="bottom", fontsize=8,
            color="#6B6B6B")
    return fig


def fig_boundary(df, b, twf, sf=SAFETY_FACTOR):
    fig, axes = plt.subplots(1, 3, figsize=(7.2, 2.8), sharey=True)
    fig.subplots_adjust(wspace=0.06)
    tq = np.linspace(df.torque_Nm.min(), df.torque_Nm.max(), 300)
    for ax, t in zip(axes, TYPES):
        s = df[df.Type == t]
        ok = s[(s.OSF == 0) & (s.TWF == 0)]
        ax.scatter(ok.torque_Nm, ok.wear_min, s=2, color=C_OK, alpha=0.25,
                   linewidths=0, label="No tool failure", rasterized=True)
        tw = s[s.TWF == 1]
        ax.scatter(tw.torque_Nm, tw.wear_min, s=12, marker="^", color="#222222",
                   label="Tool wear failure")
        os_ = s[s.OSF == 1]
        ax.scatter(os_.torque_Nm, os_.wear_min, s=12, marker="x", color=C_TOOL,
                   label="Overstrain failure")
        lim = b.loc[t, "max_strain_no_OSF"]
        ax.plot(tq, lim / tq, color=C_TOOL, lw=1.2,
                label="Overstrain boundary (wear x torque)")
        ax.plot(tq, sf * lim / tq, color=C_TOOL, lw=1.0, ls="--",
                label=f"Load-adjusted limit ({int(sf*100)}% of boundary)")
        ax.axhspan(twf["min_wear_TWF"], 260, color=C_OTHER, alpha=0.15, lw=0,
                   label="Tool wear failure zone")
        ax.set_ylim(-6, 262)
        ax.set_xlim(0, 82)
        ax.set_title(f"Type {t}  (n = {len(s):,}, OSF = {int(s.OSF.sum())})")
        ax.set_xlabel("Torque (N m)")
    axes[0].set_ylabel("Tool wear (min)")
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, loc="upper center", ncol=3, bbox_to_anchor=(0.5, -0.02),
               markerscale=1.5)
    fig.suptitle("Overstrain failures sit above a wear x torque boundary; "
                 "type L's boundary is the lowest", x=0.07, ha="left", y=1.02,
                 fontsize=9)
    return fig


def fig_tradeoff(sweep, la_full, base_tools):
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(7.2, 2.9))
    fig.subplots_adjust(wspace=0.32)
    a1.plot(sweep.limit_min, sweep.pct_tool_failures_avoided, color=C_OTHER,
            lw=1.5, label="Fixed interval")
    a1.axvline(195, color="#6B6B6B", lw=0.8, ls=":")
    a1.text(193, 5, "195 min", rotation=90, ha="right", va="bottom",
            fontsize=7, color="#6B6B6B")
    a1.set_xlabel("Fixed replacement interval (min of tool wear)")
    a1.set_ylabel("Tool-related failures avoided (%)")
    a1.set_title("a  Fixed intervals need short tool life\n"
                 "    to stop overstrain")
    a1.set_ylim(-3, 103)

    sw = sweep[sweep.limit_min >= 125]
    a2.plot(sw.tools_per_10k_min, sw.pct_tool_failures_avoided,
            color=C_OTHER, lw=1.5, label="Fixed interval (sweep)")
    for lim in (125, 150, 175, 195, 220):
        r = sweep[sweep.limit_min == lim].iloc[0]
        a2.plot(r.tools_per_10k_min, r.pct_tool_failures_avoided, "o",
                color=C_OTHER, ms=4)
        off, ha = ((-6, 4), "right") if lim == 220 else ((5, -10), "left")
        a2.annotate(f"{lim} min", (r.tools_per_10k_min, r.pct_tool_failures_avoided),
                    xytext=off, textcoords="offset points", fontsize=7, ha=ha,
                    color="#6B6B6B")
    a2.plot(la_full["tools_per_10k_min"], la_full["pct_tool_failures_avoided"],
            "D", color=C_TOOL, ms=6, label="Load-adjusted rule")
    a2.plot(base_tools, 0, "s", color="#222222", ms=5,
            label="Current practice (estimated)")
    a2.set_xlabel("Tools used per 10k cutting minutes")
    a2.set_ylabel("Tool-related failures avoided (%)")
    a2.set_title("b  Load-adjusted rule: more failures avoided\n"
                 "    per extra tool")
    a2.set_ylim(-3, 103)
    a2.legend(loc="lower right", bbox_to_anchor=(1.0, 0.08))
    return fig


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main(path):
    FIG.mkdir(exist_ok=True)
    OUT.mkdir(exist_ok=True)
    df, checks = load(path)
    df = add_features(df)
    lines = ["DATA CHECKS"] + [f"  {k}: {v}" for k, v in checks.items()]
    r0 = df.iloc[0]
    hand_P = r0.torque_Nm * r0.rpm * 2 * np.pi / 60
    assert abs(hand_P - r0.power_W) < 1e-9
    lines += ["", "WORKED EXAMPLE (row UDI 1, verified by assert)",
              f"  rpm={r0.rpm}, torque={r0.torque_Nm} N m -> omega={r0.omega_rad_s:.2f} rad/s, "
              f"P={r0.power_W:.0f} W; wear={r0.wear_min} min -> strain={r0.strain_minNm:.0f} min N m; "
              f"dT={r0.dT_K:.1f} K"]

    # Failure counts
    lines += ["", "FAILURE COUNTS",
              f"  machine failures: {int(df.failure.sum())}",
              *[f"  {m}: {int(df[m].sum())}" for m in FAIL_MODES],
              f"  tool-related (TWF or OSF): {int(df.tool_fail.sum())}"]

    # Secondary operating-window observations (not the decision of this study)
    hdf_zone = (df.dT_K < 8.6) & (df.rpm < 1380)
    pwf_zone = (df.power_W < 3500) | (df.power_W > 9000)
    lines += ["", "OTHER FAILURE BOUNDARIES (observed)",
              f"  HDF: max dT among HDF = {df.loc[df.HDF==1,'dT_K'].max():.2f} K, "
              f"max rpm among HDF = {df.loc[df.HDF==1,'rpm'].max()}",
              f"  rows with dT<8.6 K and rpm<1380: {int(hdf_zone.sum())}, "
              f"HDF rate there = {df.loc[hdf_zone,'HDF'].mean():.3f}",
              f"  PWF power range: {df.loc[df.PWF==1,'power_W'].min():.0f} to "
              f"{df.loc[df.PWF==1,'power_W'].max():.0f} W; non-PWF power range "
              f"{df.loc[df.PWF==0,'power_W'].min():.0f} to {df.loc[df.PWF==0,'power_W'].max():.0f} W",
              f"  rows with P<3500 W or P>9000 W: {int(pwf_zone.sum())}, PWF rate there = "
              f"{df.loc[pwf_zone,'PWF'].mean():.3f}"]

    # Boundaries on full data
    b, twf = boundaries(df)
    b.to_csv(OUT / "boundaries.csv")
    lines += ["", "OVERSTRAIN BOUNDARY BRACKETS (full data)", b.to_string(),
              f"  TWF wear range: {twf}",
              f"  TWF rate among rows with wear >= 200 min: "
              f"{df.loc[df.wear_min>=200,'TWF'].mean():.3f}"]

    # Current practice estimate: wear is ~uniform from 0 to the replacement point,
    # so for a constant replacement age L, mean observed wear = L/2  ->  L = 2*mean.
    base_life = 2 * df.wear_min.mean()
    base_tools = 10_000 / base_life
    lines += ["", "CURRENT PRACTICE (ESTIMATE)",
              f"  mean observed wear = {df.wear_min.mean():.2f} min -> implied "
              f"replacement age = {base_life:.1f} min -> {base_tools:.1f} tools / 10k min"]

    # Fixed interval sweep (full data)
    sweep = pd.DataFrame([{"limit_min": L, **evaluate(df, np.full(len(df), L))}
                          for L in range(50, 255, 5)])
    sweep.to_csv(OUT / "fixed_interval_sweep.csv", index=False)

    # Policy comparison, in-sample and held-out
    train, test = stratified_split(df)
    b_tr, twf_tr = boundaries(train)

    def wear_cap(twf_info):
        # just below the first observed tool wear failure, rounded down to a 5-min step
        return 5 * ((twf_info["min_wear_TWF"] - 1) // 5)

    cap, cap_tr = wear_cap(twf), wear_cap(twf_tr)
    s_lim_full = b["max_strain_no_OSF"].to_dict()
    s_lim_tr = b_tr["max_strain_no_OSF"].to_dict()
    lines += ["", f"WEAR CAP: full data {cap} min; train split {cap_tr} min "
                  f"(train min TWF wear = {twf_tr['min_wear_TWF']})"]

    policies = []
    # The held-out evaluation uses limits learned ONLY from the 70% training split.
    for name, data, slim, c in (("full data", df, s_lim_full, cap),
                                ("held-out 30% test", test, s_lim_tr, cap_tr)):
        n = len(data)
        la_name = f"load-adjusted (SF {SAFETY_FACTOR:.2f}, cap {c})"
        res = {
            "current practice (est.)": {**evaluate(data, np.full(n, base_life)),
                                        "tools_per_10k_min": base_tools},
            f"fixed {c} min": evaluate(data, np.full(n, c)),
            la_name: evaluate(data, load_adjusted_limit(data, slim, c)),
        }
        # fixed interval that matches the load-adjusted rule's failure avoidance
        target = res[la_name]["pct_tool_failures_avoided"]
        for L in range(cap, 0, -1):
            r = evaluate(data, np.full(n, L))
            if r["pct_tool_failures_avoided"] >= target:
                res[f"fixed {L} min (matches load-adjusted)"] = r
                break
        for k, v in res.items():
            policies.append({"evaluation": name, "policy": k, **v})
    pol = pd.DataFrame(policies)
    # The "current practice" row counts failures beyond the average age as avoided,
    # which is meaningless; overwrite with zero avoided by definition.
    m = pol.policy.str.startswith("current")
    pol.loc[m, "tool_failures_avoided"] = 0
    pol.loc[m, "pct_tool_failures_avoided"] = 0.0
    pol.loc[m, "tool_failures_remaining"] = pol.loc[m, "tool_failures_baseline"]
    pol.loc[m, "all_failures_remaining"] = [int(df.failure.sum()), int(test.failure.sum())]
    pol.loc[m, "mean_planned_life_min"] = base_life
    pol["pct_more_tools_vs_current"] = 100 * (pol.tools_per_10k_min / base_tools - 1)
    pol.round(2).to_csv(OUT / "policy_comparison.csv", index=False)
    lines += ["", "TRAIN-SPLIT BOUNDARIES", b_tr.to_string(), "",
              "POLICY COMPARISON", pol.round(2).to_string(index=False)]

    # Sensitivity of the load-adjusted rule to the safety factor (held-out data)
    sens = []
    for sf in (1.00, 0.95, 0.90, 0.85, 0.80):
        r = evaluate(test, load_adjusted_limit(test, s_lim_tr, cap_tr, sf))
        sens.append({"safety_factor": sf, **r,
                     "pct_more_tools_vs_current": 100 * (r["tools_per_10k_min"] / base_tools - 1)})
    sens = pd.DataFrame(sens)
    sens.round(2).to_csv(OUT / "safety_factor_sensitivity.csv", index=False)
    lines += ["", "SAFETY FACTOR SENSITIVITY (held-out test)", sens.round(2).to_string(index=False)]

    # Which tool failures does the load-adjusted rule miss? (full data)
    la_lim = load_adjusted_limit(df, s_lim_full, cap)
    missed = df[(df.tool_fail == 1) & (df.wear_min <= la_lim)]
    lines += ["", f"TOOL FAILURES NOT AVOIDED BY LOAD-ADJUSTED RULE (full data): {len(missed)}",
              missed[["Type", "wear_min", "torque_Nm", "strain_minNm", "TWF", "OSF"]].to_string()]

    # Share of time-in-use given up
    lines += ["", "PLANNED TOOL LIFE",
              f"  load-adjusted: median {np.median(la_lim):.0f} min, "
              f"5th pct {np.percentile(la_lim,5):.0f}, 95th pct {np.percentile(la_lim,95):.0f}",
              f"  share of jobs where the rule cuts life below 195 min: {np.mean(la_lim < cap):.3f}"]

    (OUT / "summary.txt").write_text("\n".join(lines))

    la_full = pol[(pol.evaluation == "full data") & pol.policy.str.startswith("load")].iloc[0]
    figs = {
        "fig1_failure_modes.png": fig_failure_modes(df),
        "fig2_overstrain_boundary.png": fig_boundary(df, b, twf),
        "fig3_policy_tradeoff.png": fig_tradeoff(sweep, la_full, base_tools),
    }
    for name, f in figs.items():
        f.savefig(FIG / name)
    return df, pol, sens, figs, lines


if __name__ == "__main__":
    data_path = sys.argv[1] if len(sys.argv) > 1 else HERE / "data" / "ai4i2020.csv"
    _, _, _, figs, lines = main(data_path)
    print("\n".join(lines))
    for f in figs.values():
        plt.close(f)
