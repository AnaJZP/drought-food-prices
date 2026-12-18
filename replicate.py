"""Reproduces the estimates of the paper from the processed data in ./data.
Run:  python replicate.py      (about 3 minutes; Python 3, numpy, pandas, scipy)
Output: ./output/estimates.csv  (one row per estimate; column `item` says where it is used)"""
import os, sys
import numpy as np, pandas as pd
os.chdir(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.getcwd())
from est_functions import *

D = "data/"; OUT = []
def keep(item, spec, r):
    r = pd.DataFrame(r if isinstance(r, list) else r).assign(item=item, spec=spec); OUT.append(r)
    print(f"{item:9}{spec:62}" + "  ".join(f"h{int(x.h)}: {x.b:.3f} ({x.t:.2f}) [{x.p:.3f}]" for x in r.itertuples()))

# ---------------------------------------------------------------- quantities (Table 2, Section 4.1)
Q = pd.read_csv(D + "quantities_state_cycle_regime.csv")
Q["cell_id"] = Q.state.astype(str) + Q.cycle + Q.regime
def quantity(d, y, xs, item, spec):
    k = d.dropna(subset=[y] + xs); M = absorb(k[[y] + xs].values, [k.cell_id.values, k.year.values])
    ka = k.cell_id.nunique() + k.year.nunique() - 1
    for j, v in enumerate(xs):
        keep(item, f"{spec} | {y} | {v}", [dict(h=0, n=len(k), **wild_bootstrap(M[:, 0], M[:, 1:], j, k.state.values, 999, ka))])
for a, b, it in ((2010, 2024, "Table 2"), (2010, 2017, "Sec 4.1"), (2018, 2024, "Sec 4.1")):
    q = Q[Q.year.between(a, b)].copy(); q["rainfed_c"] = (q.regime == "Temporal") * 1.0; q["rainfed_c"] -= q.rainfed_c.mean()
    for y in ("area_lost_pct", "log_volume"):
        for r in ("Riego", "Temporal"): quantity(q[q.regime == r], y, ["severity"], it, f"{a}-{b} {r}")
        q["severity_x_rainfed"] = q.severity * q.rainfed_c; quantity(q, y, ["severity", "severity_x_rainfed"], it, f"{a}-{b} pooled")
q = Q.copy(); q["rainfed_c"] = (q.regime == "Temporal") * 1.0; q["rainfed_c"] -= q.rainfed_c.mean(); q["rain_deficit_x_rainfed"] = q.rain_deficit * q.rainfed_c
for y in ("area_lost_pct", "log_volume"):
    for r in ("Riego", "Temporal"):
        quantity(q[q.regime == r], y, ["share_D0_D1", "share_D2", "share_D3_D4"], "Sec 4.1", f"categories {r}")
        quantity(q[q.regime == r], y, ["rain_deficit", "temperature_anomaly"], "Sec 4.1", f"rainfall {r}")
    quantity(q, y, ["rain_deficit", "rain_deficit_x_rainfed"], "Sec 4.1", "rainfall pooled")

# ---------------------------------------------------------------- price panel
A = pd.read_csv(D + "price_panel_43_items.csv.gz", parse_dates=["date"], dtype={"city": str, "item": str})
I = pd.read_csv(D + "items.csv", dtype={"item": str})
A = A.merge(I[["item", "irrigation_share", "import_share_pct"]], on="item"); A["cell"] = A.city + "_" + A.item; A["item_month"] = A.item + A.date.dt.strftime("%Y%m")
A["item_calendar_month"] = A.item + "_" + A.date.dt.month.astype(str)
T = A[A.pi.abs() <= 50]                       # baseline: monthly changes above 50 pp removed
IM = ("cell", "item_month"); LOC, SUP = "drought_local", "drought_supply"
rain = lambda d: d[d.irrigation_share < .7]; irr = lambda d: d[d.irrigation_share >= .7]
M = window(T, "2018-01-01", "2024-12-31"); U = window(A, "2018-01-01", "2024-12-31"); H = range(3, 9)

keep("Table 3", "rain-fed: local drought", local_projection(rain(M), CONTROLS, LOC, H))
keep("Table 3", "irrigated: temperature squared", local_projection(irr(M), CONTROLS, "temp2", H, "date"))
keep("Table 4", "local drought x irrigation share", local_projection(interact(M, LOC), CONTROLS + ["inter"], "inter", H))
keep("Table 4", "temperature squared x irrigation share", local_projection(interact(M, "temp2"), CONTROLS + ["inter"], "inter", H, "date"))
for nm, d in (("rain-fed", rain(M)), ("irrigated", irr(M))): keep("Table 5", f"{nm}: supply-region drought", local_projection(d, CONTROLS, SUP, range(11), "date"))
keep("Table 5", "supply-region drought x irrigation share", local_projection(interact(M, SUP), CONTROLS + ["inter"], "inter", range(11), "date"))
keep("Sec 4.2", "rain-fed: supply-region drought, item seasonality", local_projection(rain(M), CONTROLS, SUP, [8], "date", ("cell", "date", "item_calendar_month")))

# ---------------------------------------------------------------- Table 6
S8 = [7, 8]; SEA = ("cell", "date", "item_calendar_month"); W = window(A.assign(pi=A.pi.clip(-50, 50)), "2018-01-01", "2024-12-31")
def both(spec, d, regs=CONTROLS, v=LOC, fe=("cell", "date"), f=local_projection):
    keep("Table 6", spec + " | rain-fed", f(rain(d), regs, v, S8, fe=fe)); keep("Table 6", spec + " | x irrigation", f(interact(d, v), list(regs) + ["inter"], "inter", S8, fe=fe))
both("Driscoll-Kraay", M, f=driscoll_kraay); both("item x calendar month effects", M, fe=SEA); both("item x month effects", M, [LOC], fe=IM)
both("extreme values kept", U); both("winsorized", W); both("own state kept", M, ["temp", "temp2", LOC, "drought_supply_full"])
M["local_D2"] = (M[LOC] > 2) * 1.0; both("indicator D2 or worse", M, ["temp", "temp2", "local_D2", "supply_D2"], "local_D2")
both("six-month rainfall deficit", M, ["temp", "temp2", "rain_deficit_6m"], "rain_deficit_6m")
R = rain(M); mb = R.item.isin(["006", "007", "014", "016", "068", "069"]); lo = R.import_share_pct < 18
for nm, d in (("without maize and beans", R[~mb]), ("maize and beans", R[mb]), ("import share below 18%", R[lo]), ("import share 18% or more", R[~lo]), ("producing states", R[R.producing_state == 1]), ("other states", R[R.producing_state == 0])):
    keep("Table 6", nm, local_projection(d, CONTROLS, LOC, S8))
for nm, X in (("", M), (", extreme values kept", U)):
    X = rain(X).copy(); X["by_import"] = X[LOC] * X.import_share_pct / 100; X["by_high"] = X[LOC] * (X.import_share_pct >= 18)
    for v in ("by_import", "by_high"):
        for c in ("state", "item"): keep("Sec 4.3", f"rain-fed, local drought {v}, item x month effects, clustered by {c}{nm}", local_projection(X, [LOC, v], v, S8, c, IM))
L = R[LOC]; R = R.assign(D0_D1=((L > 0) & (L <= 2)) * 1.0, D2=((L > 2) & (L <= 3)) * 1.0, D3_D4=(L > 3) * 1.0)
for v in ("D0_D1", "D2", "D3_D4"): keep("Sec 4.3", f"rain-fed, category {v}", local_projection(R, ["temp", "temp2", "D0_D1", "D2", "D3_D4", SUP], v, S8))

# ---------------------------------------------------------------- Table 7
for a, b in ((2003, 2017), (2010, 2024), (2014, 2024), (2018, 2022), (2018, 2024)):
    d = window(T, f"{a}-01-01", f"{b}-12-31"); u = window(A, f"{a}-01-01", f"{b}-12-31"); w = f"{a}-{b} "
    keep("Table 7", w + "local, rain-fed", local_projection(rain(d), CONTROLS, LOC, [8])); keep("Table 7", w + "local, rain-fed, extreme values kept", local_projection(rain(u), CONTROLS, LOC, [8]))
    keep("Table 7", w + "local, irrigated", local_projection(irr(d), CONTROLS, LOC, [8])); keep("Table 7", w + "supply-region, rain-fed", local_projection(rain(d), CONTROLS, SUP, [8], "date"))
    keep("Table 7", w + "supply-region x irrigation", local_projection(interact(d, SUP), CONTROLS + ["inter"], "inter", [8], "date"))
    z = interact(d, LOC); keep("Table 7", w + "local x irrigation", local_projection(z, CONTROLS + ["inter"], "inter", [8])); keep("Table 7", w + "local x irrigation, Driscoll-Kraay", driscoll_kraay(z, CONTROLS + ["inter"], "inter", [8]))
    keep("Table 7", w + "local x irrigation, item x month", local_projection(z, [LOC, "inter"], "inter", [8], fe=IM)); keep("Table 7", w + "local x irrigation, item x month, extreme values kept", local_projection(interact(u, LOC), [LOC, "inter"], "inter", [8], fe=IM))
for a in range(2003, 2019): keep("Sec 4.4", f"{a}-2024 local x irrigation, item x month", local_projection(interact(window(T, f"{a}-01-01", "2024-12-31"), LOC), [LOC, "inter"], "inter", [8], fe=IM))

keep("Sec 4.4", "2010-2024 local x irrigation, month effects, extreme values kept", local_projection(interact(window(A, "2010-01-01", "2024-12-31"), LOC), CONTROLS + ["inter"], "inter", [8]))
z = M[M.import_share_pct < 18].copy(); z["irr_c"] = z.irrigation_share - z.irrigation_share.mean(); z = interact(z, LOC)
keep("Sec 4.3", "items with low import share, local x irrigation, month effects", local_projection(z, CONTROLS + ["inter"], "inter", [8])); keep("Sec 4.3", "items with low import share, local x irrigation, item x month effects", local_projection(z, [LOC, "inter"], "inter", [8], fe=IM))
for i in sorted(rain(M).item.unique()): keep("Sec 4.3", f"rain-fed, local drought, without item {i}", local_projection(rain(M)[rain(M).item != i], CONTROLS, LOC, [8]))

# ---------------------------------------------------------------- national item-level prices (Section 4.3)
core = pd.read_csv(D + "national_non_agricultural_inflation.csv", parse_dates=["date"])
for a in (2018, 2003):
    z = T[T.date >= f"{a}-01-01"].groupby(["item", "date"]).agg(pi=("pi", "mean"), S=("drought_supply_full", "mean"), temp=("temp", "mean"), temp2=("temp2", "mean"), irrigation_share=("irrigation_share", "first")).reset_index().merge(core, on="date").sort_values(["item", "date"])
    for k in (1, 2, 3): z[f"pi_l{k}"] = z.groupby("item").pi.shift(k); z[f"c{k}"] = z.groupby("item").core.shift(k)
    z["cell"] = z.item; z["icm"] = z.item + z.date.dt.month.astype(str)
    for nm, f in (("rain-fed", rain), ("irrigated", irr)): 
        for e, g in (("", lambda *x: local_projection(*x, "date", ("icm",))), (", Driscoll-Kraay", lambda *x: driscoll_kraay(*x, ("icm",)))): keep("Sec 4.3", f"national {a}-2024 {nm}{e}", g(f(z), ["S", "temp", "temp2", "core", "c1", "c2", "c3"], "S", [8]))

# ---------------------------------------------------------------- crop x year panel (Section 4.3)
Y = pd.read_csv(D + "crop_year_panel.csv")
for y in ("log_volume_100", "price_change_pct"):
    for nm, d in (("all crops", Y), ("rain-fed-intensive crops", Y[Y.irrigation_share < .7])):
        k = d.dropna(subset=[y, "drought_supply"]); Z = absorb(k[[y, "drought_supply"]].values, [k.crop.values, k.year.values])
        keep("Sec 4.3", f"crop-year, {nm}, {y}", [dict(h=0, n=len(k), **wild_bootstrap(Z[:, 0], Z[:, 1:], 0, k.crop.values, 999, k.crop.nunique() + k.year.nunique() - 1))])

# ---------------------------------------------------------------- placebos (Section 4.3)
F = pd.read_csv(D + "placebo_fortnightly_index.csv.gz", parse_dates=["date"], dtype={"city": str, "item": str}); F["cell"] = F.city + "_" + F.item; F["irrigation_share"] = 0.0
for g, d in F.groupby("group"): keep("Sec 4.3", f"placebo, local drought: {g}", local_projection(window(d, "2018-01-01", "2024-12-31"), [LOC], LOC, [3, 5, 6, 7, 8]))
X = pd.read_csv(D + "matched_model_index.csv.gz", parse_dates=["date"], dtype={"city": str, "item": str}); S = pd.read_csv(D + "city_month_shocks.csv.gz", parse_dates=["date"], dtype={"city": str})
def lagged(d):
    d = d.sort_values(["cell", "date"]).copy()
    for k in (1, 2, 3): d[f"pi_l{k}"] = d.groupby("cell").pi.shift(k)
    return d
C = pd.read_csv(D + "concordance_siap_cpi.csv", dtype=str)
N = X[~X.item.isin(C.cpi_item)].merge(S, on=["city", "date"]); N["cell"] = N.city + "_" + N.item; N = lagged(N)
keep("Sec 4.3", "placebo, 221 items, average supply-region drought", two_way(N, ["average_supply"], "average_supply", range(11)))
keep("Sec 4.3", "placebo, 221 items, local drought", local_projection(N, [LOC], LOC, [1, 2, 3, 5, 6, 7, 8]))

# ---------------------------------------------------------------- two price indices, nine vegetables (Section 4.3)
V = T[T.item.isin(["060", "061", "063", "065", "070", "071", "073", "075", "076"])].merge(X.rename(columns={"pi": "pi_matched"}), on=["city", "item", "date"])
for nm, c in (("matched-model index", "pi_matched"), ("fortnightly index", "pi")):
    d = lagged(V.assign(pi=V[c])); keep("Sec 4.3", f"nine vegetables, {nm}, temperature squared", two_way(d, CONTROLS, "temp2", [2])); keep("Sec 4.3", f"nine vegetables, {nm}, supply-region drought", two_way(d, CONTROLS, SUP, [8]))
pd.concat(OUT).to_csv("output/estimates.csv", index=False)
