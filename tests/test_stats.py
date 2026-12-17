import numpy as np
import pandas as pd

from tilt.stats import mean_cluster, ols_cluster


def test_ols_matches_numpy_and_cluster_se_is_larger_with_correlated_groups():
    rng = np.random.default_rng(3)
    groups = np.repeat(np.arange(200), 20)
    shock = rng.normal(0, 1, 200)[groups]          # shared within each group
    x = rng.normal(0, 1, len(groups)) + shock
    y = 1.0 + 2.0 * x + shock + rng.normal(0, 1, len(groups))
    X = pd.DataFrame({"const": 1.0, "x": x})
    f = ols_cluster(y, X, groups)
    beta = np.linalg.lstsq(X.to_numpy(), y, rcond=None)[0]
    assert np.allclose(f.coef, beta)
    # Naive (iid) standard error for comparison
    e = y - X.to_numpy() @ beta
    s2 = e @ e / (len(y) - 2)
    naive = np.sqrt(np.diag(s2 * np.linalg.inv(X.to_numpy().T @ X.to_numpy())))
    assert f.se[1] > naive[1]


def test_mean_cluster_one_obs_per_group_equals_usual_se():
    y = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
    m, se, n = mean_cluster(y, np.arange(5))
    assert m == 3.0 and n == 5
    assert abs(se - y.std(ddof=1) / np.sqrt(5)) < 1e-12
