"""Fit the time + settings wear model on all usable NASA mill tools and export it for the planner page.

Usage: python mill_study/export_planner_model.py path/to/mill.mat
Writes docs/planner/model.json: raw-unit coefficients, held-out residual quantiles, data ranges.
"""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
sys.path.insert(0, str(Path(__file__).resolve().parent))
import mill_study as ms

F, bad = ms.load(sys.argv[1])
G = F[~F.idx.isin([b[0] for b in bad])].copy()
G["steel"] = (G.material == 2).astype(int)
L = G.dropna(subset=["VB"]).copy()
L = L.assign(tD=L.time * L.DOC, tF=L.time * L.feed, tS=L.time * L.steel)
cases = [c for c in sorted(L.case.unique()) if (L.case == c).sum() >= 3]
L = L[L.case.isin(cases)]
cols = ["time", "DOC", "feed", "steel", "tD", "tF", "tS"]
m = make_pipeline(StandardScaler(), Ridge(alpha=1.0)).fit(L[cols], L.VB)
sc, rg = m.named_steps["standardscaler"], m.named_steps["ridge"]
coef = rg.coef_ / sc.scale_
icpt = rg.intercept_ - np.sum(rg.coef_ * sc.mean_ / sc.scale_)
# check raw-unit form reproduces the pipeline
assert np.allclose(L[cols].values @ coef + icpt, m.predict(L[cols]))
P = pd.read_csv(Path(__file__).resolve().parent / "outputs" / "loto_predictions.csv").dropna(subset=["VB", "B_time"])
res = (P.VB - P.B_time).values      # held-out residuals: measured minus predicted
q = {f"q{int(p*100)}": float(np.quantile(res, p)) for p in (0.5, 0.8, 0.9, 0.95)}
out = {"intercept": float(icpt), "coef": dict(zip(cols, map(float, coef))),
       "heldout_residual_quantiles_mm": q, "heldout_mae_mm": float(np.mean(np.abs(res))),
       "n_tools": int(len(cases)), "n_points": int(len(L)), "limit_mm": ms.LIMIT,
       "ranges": {"DOC_mm": [0.75, 1.5], "feed_mm_rev": [0.25, 0.5], "time_min": [0.0, float(L.time.max())]},
       "source": "NASA Ames / UC Berkeley Mill Data Set; model: StandardScaler + Ridge(alpha=1) on time, DOC, feed, steel and time interactions"}
dst = Path(__file__).resolve().parent.parent / "docs" / "planner" / "model.json"
dst.write_text(json.dumps(out, indent=2)); print(json.dumps(out, indent=2))
