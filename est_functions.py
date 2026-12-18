"""Estimation functions: two-way absorption, clustered OLS, restricted wild cluster
bootstrap (Rademacher, null imposed), Driscoll-Kraay errors and local projections."""
import numpy as np, pandas as pd

LAGS = ["pi_l1", "pi_l2", "pi_l3"]
CONTROLS = ["temp", "temp2", "drought_local", "drought_supply"]

def absorb(X, groups, tol=1e-8, maxit=500):
    """Partial out several sets of fixed effects by alternating projections."""
    X = np.asarray(X, float).copy()
    cs = [pd.factorize(g)[0] for g in groups]
    ns = [c.max() + 1 for c in cs]
    cn = [np.maximum(np.bincount(c, minlength=n), 1) for c, n in zip(cs, ns)]
    for j in range(X.shape[1]):
        x = X[:, j]
        for _ in range(maxit):
            d = 0.0
            for c, n, k in zip(cs, ns, cn):
                m = np.bincount(c, weights=x, minlength=n) / k
                x = x - m[c]
                d = max(d, np.abs(m).max())
            if d < tol:
                break
        X[:, j] = x
    return X

def wild_bootstrap(y, X, j, clusters, B=999, k_abs=0, seed=1):
    """Coefficient j: estimate, clustered s.e., t and bootstrap p-value for H0: b_j = 0."""
    c = pd.factorize(clusters)[0]; G = c.max() + 1; N, K = X.shape
    XX = np.linalg.pinv(X.T @ X); b = XX @ (X.T @ y); e = y - X @ b
    sums = lambda v: np.stack([np.bincount(c, weights=X[:, k] * v, minlength=G) for k in range(K)], 1)
    f = (G / (G - 1.0)) * ((N - 1.0) / max(N - K - k_abs, 1.0))
    V = XX @ (sums(e).T @ sums(e)) @ XX * f
    se = np.sqrt(np.maximum(np.diag(V), 1e-300)); t0 = b[j] / se[j]
    Xr = np.delete(X, j, 1); fr = Xr @ (np.linalg.pinv(Xr.T @ Xr) @ (Xr.T @ y)); u = y - fr
    Cf, Cu = sums(fr), sums(u); A = np.stack([sums(X[:, m]) for m in range(K)], 2)
    W = np.random.default_rng(seed).choice([-1.0, 1.0], size=(B, G)); ts = np.empty(B)
    for r in range(B):
        sg = Cf + W[r][:, None] * Cu; bs = XX @ sg.sum(0); z = (sg - A @ bs) @ XX[j]
        ts[r] = bs[j] / np.sqrt(max(f * (z @ z), 1e-300))
    return dict(b=b[j], se=se[j], t=t0, p=float((np.abs(ts) >= abs(t0)).mean()), clusters=G)

def _stack(d, regs, h, fe, lags=True):
    cols = list(regs) + (LAGS if lags else [])
    s = d.dropna(subset=cols + ["pi"]); g = s.groupby("cell", observed=True).pi
    k = s.assign(_y=sum(g.shift(-i) for i in range(h + 1))).dropna(subset=["_y"])
    return k, cols, absorb(k[["_y"] + cols].values, [k[c].values for c in fe])

def local_projection(d, regs, interest, H, cluster="state", fe=("cell", "date"), B=999):
    """Cumulative inflation from t to t+h on regs; returns one row per horizon."""
    out = []
    for h in H:
        k, cols, M = _stack(d, regs, h, fe)
        ka = sum(k[c].nunique() for c in fe) - 1
        r = wild_bootstrap(M[:, 0], M[:, 1:], cols.index(interest), k[cluster].values, B, ka)
        out.append(dict(h=h, n=len(k), **r))
    return pd.DataFrame(out)

def driscoll_kraay(d, regs, interest, H, fe=("cell", "date")):
    from scipy.stats import t as tdist
    out = []
    for h in H:
        k, cols, M = _stack(d, regs, h, fe); y, X = M[:, 0], M[:, 1:]
        Q = np.linalg.pinv(X.T @ X); b = Q @ (X.T @ y); e = y - X @ b
        c = pd.factorize(k.date, sort=True)[0]
        S = np.stack([np.bincount(c, weights=X[:, j] * e) for j in range(X.shape[1])], 1)
        O = S.T @ S; L = h + 3
        for l in range(1, L + 1):
            G1 = S[l:].T @ S[:-l]; O = O + (1 - l / (L + 1)) * (G1 + G1.T)
        V = Q @ O @ Q; j = cols.index(interest); t = b[j] / np.sqrt(V[j, j])
        out.append(dict(h=h, n=len(k), b=b[j], se=np.sqrt(V[j, j]), t=t, p=2 * (1 - tdist.cdf(abs(t), len(S) - 1)), clusters=len(S)))
    return pd.DataFrame(out)

def window(P, start, end):
    """Select years, rebuild the lags inside the window and centre the irrigation share."""
    d = P[(P.date >= start) & (P.date <= end)].sort_values(["cell", "date"]).copy()
    for k in (1, 2, 3):
        d[f"pi_l{k}"] = d.groupby("cell", observed=True).pi.shift(k)
    d["irr_c"] = d.irrigation_share - d.irrigation_share.mean()
    return d

def interact(d, v, by="irr_c"):
    return d.assign(inter=d[v] * d[by])

def two_way(d, regs, interest, H, fe=("cell", "date")):
    """Local projection with errors clustered by state and by month (asymptotic)."""
    from scipy.stats import t as tdist
    out = []
    for h in H:
        k, cols, M = _stack(d, regs, h, fe); y, X = M[:, 0], M[:, 1:]
        Q = np.linalg.pinv(X.T @ X); b = Q @ (X.T @ y); e = y - X @ b
        a1 = pd.factorize(k.state)[0]; a2 = pd.factorize(k.date)[0]
        def meat(c):
            c = pd.factorize(c)[0]; S = np.stack([np.bincount(c, weights=X[:, j] * e) for j in range(X.shape[1])], 1); return S.T @ S
        G = min(a1.max(), a2.max()) + 1; N = len(y); K = X.shape[1] + sum(k[c].nunique() for c in fe) - 1
        V = Q @ (meat(a1) + meat(a2) - meat(a1 * 100000 + a2)) @ Q * (G / (G - 1.0)) * ((N - 1.0) / (N - K))
        j = cols.index(interest); t = b[j] / np.sqrt(V[j, j])
        out.append(dict(h=h, n=N, b=b[j], se=np.sqrt(V[j, j]), t=t, p=2 * (1 - tdist.cdf(abs(t), G - 1)), clusters=G))
    return pd.DataFrame(out)
