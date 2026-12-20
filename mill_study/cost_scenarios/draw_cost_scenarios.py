"""Redraw the illustrative cost chart: fixed schedule vs. time + settings model only."""
from pathlib import Path
import pandas as pd, numpy as np, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
HERE = Path(__file__).resolve().parent
O = pd.read_csv(HERE / "scenario_results.csv", index_col="scenario")
fig, ax = plt.subplots(figsize=(7.2, 2.8))
x = np.arange(len(O)); w = 0.34
for i, (c, lab, col) in enumerate([("schedule", "Fixed schedule", "#2f2f2f"),
                                   ("time_settings_model", "Time + settings model", "#1f6f50")]):
    v = O[c] / 1000
    ax.bar(x + (i - 0.5) * w, v, w, label=lab, color=col)
    for xi, vi in zip(x + (i - 0.5) * w, v):
        ax.text(xi, vi * 1.08, f"${vi:,.1f}k", ha="center", va="bottom", fontsize=7)
ax.set_yscale("log"); ax.set_ylim(1, 400)
ax.set_xticks(x, [f"{s}\n(late change = {O.loc[s, 'r']:.1f}x a routine change)" for s in O.index], fontsize=8)
ax.set_ylabel("Assumed yearly cost, $ thousands", fontsize=8)
ax.set_title("Illustrative yearly cost for one cutter: fixed schedule vs. time + settings model", fontsize=9, loc="left")
ax.legend(frameon=False, fontsize=8, loc="upper left"); ax.spines[["top", "right"]].set_visible(False); ax.tick_params(labelsize=8)
fig.tight_layout(); fig.savefig(HERE / "fig_cost_scenarios.png", dpi=200); plt.close(fig)
print("wrote", HERE / "fig_cost_scenarios.png")
