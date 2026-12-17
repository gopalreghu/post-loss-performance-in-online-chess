"""OLS and means with standard errors clustered by player (CR1)."""

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass
class Fit:
    names: list[str]
    coef: np.ndarray
    se: np.ndarray
    n: int
    clusters: int

    def table(self):
        t = self.coef / self.se
        return pd.DataFrame({"term": self.names, "coef": self.coef, "se": self.se, "t": t,
                             "ci_low": self.coef - 1.96 * self.se, "ci_high": self.coef + 1.96 * self.se})

    def get(self, name):
        i = self.names.index(name)
        return float(self.coef[i]), float(self.se[i])


def ols_cluster(y, X, groups):
    """OLS of y on X (X must already contain a constant if you want one)."""
    names = list(X.columns)
    Xv = X.to_numpy(float)
    yv = np.asarray(y, float)
    g_codes, g_index = pd.factorize(pd.Series(groups).to_numpy())
    n, k = Xv.shape
    G = len(g_index)
    XtX_inv = np.linalg.pinv(Xv.T @ Xv)
    beta = XtX_inv @ (Xv.T @ yv)
    e = yv - Xv @ beta
    # per-cluster sums of x_i * e_i, one column at a time to save memory
    S = np.column_stack([np.bincount(g_codes, weights=Xv[:, j] * e, minlength=G) for j in range(k)])
    meat = S.T @ S
    c = (G / (G - 1)) * ((n - 1) / (n - k)) if G > 1 and n > k else 1.0
    V = c * XtX_inv @ meat @ XtX_inv
    return Fit(names, beta, np.sqrt(np.clip(np.diag(V), 0.0, None)), n, G)


def mean_cluster(y, groups):
    y = np.asarray(y, float)
    if len(y) == 0:
        return float("nan"), float("nan"), 0
    f = ols_cluster(y, pd.DataFrame({"const": np.ones(len(y))}), groups)
    return float(f.coef[0]), float(f.se[0]), len(y)
