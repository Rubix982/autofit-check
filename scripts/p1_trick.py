"""Plain TabPFN-4, and plain TabPFN-4 with the one trick its Kaggle note hands Autofit's agent, as two submissions.

    .venv/bin/python -I scripts/p1_trick.py prudential            # writes data/subs/<key>-{plain,trick}.csv
    .venv/bin/python -I scripts/p1_trick.py bnp-paribas
    .venv/bin/python -I scripts/p1_trick.py santander-transaction
    .venv/bin/python -I scripts/p1_trick.py <key> --dry            # sizes and metered cost only, no API call

Calls the TabPFN API with the key in ~/.config/priorlabs/token. No agent and no Claude: each submission is one fixed
pipeline. The models come from Autofit's own `get_model()` (TabPFN-4, `v4_default`, 4 estimators, the baseline's
seed 0), so "plain" is TabPFN-4 as Autofit's baseline runs it. The trick is written from the words of Autofit's
note for the competition (`sources/autofit/qa/kaggle/notes/<key>.md`) and nothing else:

  prudential             regression on the grade; cut points between grades tuned on held-out predictions with
                         Autofit's own `fit_cut_points` (plain: the grade nearest the prediction, Autofit's default)
  bnp-paribas            a contract is {v22, v40 - v50}; ordered by v50, the targets of the previous and next claim
                         in the same contract (and the contract's size) as three extra columns. v40 - v50 is rounded
                         to the coarsest decimals at which neighbouring training claims still agree on the target
                         95% of the time (training labels only)
  santander-transaction  per var_* column, how often each value occurs, counted over train plus the real test
                         rows (a test row is synthetic when none of its values is unique in its column among the
                         test rows), as 200 extra columns

Before every fit the server quotes its cost (`estimate_cost`, from row and column counts only) and the script
stops if the credits already used plus the quote would pass CAP_CREDITS (3,000,000 by default; the free plan allows
20,000,000). Every fit is recorded in results/p1_runs/<key>.json: rows, columns, the quote, the credits actually
charged, seconds.
"""

import json
import os
import pathlib
import sys
import time

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA, SUBS, RUNS = ROOT / "data", ROOT / "data" / "subs", ROOT / "results" / "p1_runs"
COMP = json.loads((ROOT / "sources/autofit/qa/kaggle/competitions.json").read_text())
SEED = 0  # Autofit's _SETUP_SEED: the baseline's TabPFN seed


def load(key):
    c = COMP[key]
    folder = DATA / key
    train = pd.read_csv(folder / c["train_file"])
    test = pd.read_csv(folder / c["test_file"])
    return c, train, test


def model(kind):
    from autofit.core.models import get_model
    return get_model("tabpfn-regressor" if kind == "regression" else "tabpfn", random_state=SEED)


CAP_CREDITS = int(os.environ.get("CAP_CREDITS", 3_000_000))  # our own cap, well under the free plan's 20,000,000


def quote(n_fit, n_pred, n_cols):
    """The server's quote for one fit and predict, from row and column counts only (no upload, no quota)."""
    from autofit.core.models import N_ESTIMATORS
    import tabpfn_client as tc
    shape = lambda n: np.broadcast_to(np.zeros(1, dtype=np.float32), (n, n_cols))
    r = tc.estimate_cost(shape(n_fit), shape(n_pred), model_version="v4", operation="predict", n_estimators=N_ESTIMATORS)
    return int(float(r.estimated_cost))


def used():
    import re
    import tabpfn_client as tc
    return int(float(re.search(r"used ([\d.]+) of", tc.get_api_usage()).group(1)))


class Log:
    def __init__(self, key, dry):
        self.key, self.dry, self.fits = key, dry, []

    def fit_predict(self, what, kind, X_fit, y_fit, X_pred):
        units = quote(len(X_fit), len(X_pred), X_fit.shape[1])
        print(f"  {what}: fit {len(X_fit):,} x {X_fit.shape[1]} columns, predict {len(X_pred):,}; quoted {units:,} credits")
        rec = {"what": what, "fit_rows": len(X_fit), "pred_rows": len(X_pred), "columns": X_fit.shape[1], "quoted": units}
        self.fits.append(rec)
        if self.dry:
            return None
        before = used()
        if before + units > CAP_CREDITS:
            sys.exit(f"stop: {before:,} credits used + {units:,} quoted would pass our cap of {CAP_CREDITS:,}")
        rec["used_before"] = before
        t0 = time.perf_counter()
        m = model(kind)
        m.fit(X_fit, y_fit)
        out = m.predict(X_pred) if kind == "regression" else m.predict_proba(X_pred)
        rec["seconds"] = round(time.perf_counter() - t0, 1)
        rec["used_after"] = used()
        rec["charged"] = rec["used_after"] - before
        print(f"    done in {rec['seconds']} s; charged {rec['charged']:,} credits (quoted {units:,})")
        return np.asarray(out)

    def save(self, extra):
        RUNS.mkdir(parents=True, exist_ok=True)
        rec = {"key": self.key, "dry": self.dry, "fits": self.fits, "quoted_total": sum(f["quoted"] for f in self.fits),
               "charged_total": sum(f.get("charged", 0) for f in self.fits)}
        rec.update(extra)
        if not self.dry:
            (RUNS / f"{self.key}.json").write_text(json.dumps(rec, indent=1))
        print(f"  quoted total {rec['quoted_total']:,} credits; charged {rec['charged_total']:,}")


def write(key, variant, ids, id_col, col, values):
    SUBS.mkdir(parents=True, exist_ok=True)
    path = SUBS / f"{key}-{variant}.csv"
    pd.DataFrame({id_col: ids, col: values}).to_csv(path, index=False)
    print(f"  wrote {path.relative_to(ROOT)}")


def prudential(log):
    from autofit.core.postprocess import fit_cut_points
    c, train, test = load("prudential")
    y = train["Response"].astype(float)
    X = train.drop(columns=["Id", "Response"])
    Xt = test.drop(columns=["Id"])
    classes = np.sort(y.unique())
    # one held-out fold for the cut points, as Autofit's single-fold QA setup does
    rng = np.random.default_rng(SEED)
    val = rng.random(len(X)) < 0.2
    p_val = log.fit_predict("held-out fold (cut points)", "regression", X[~val], y[~val], X[val])
    p_test = log.fit_predict("full training set", "regression", X, y, Xt)
    extra = {}
    if p_test is not None:
        nearest = classes[np.abs(p_test[:, None] - classes[None, :]).argmin(axis=1)].astype(int)
        cuts = fit_cut_points(p_val, y[val].to_numpy(), classes)
        graded = classes[np.searchsorted(cuts, p_test, side="right")].astype(int)
        write("prudential", "plain", test["Id"], "Id", "Response", nearest)
        write("prudential", "trick", test["Id"], "Id", "Response", graded)
        extra = {"cut_points": cuts.tolist(), "halfway_points": ((classes[1:] + classes[:-1]) / 2).tolist(),
                 "test_grades_changed_by_cut_points": int((nearest != graded).sum())}
    log.save(extra)


def bnp(log):
    c, train, test = load("bnp-paribas")
    y = train["target"]
    allrows = pd.concat([train.assign(_train=1), test.assign(_train=0, target=np.nan)], ignore_index=True)

    # the note: {v22, v40 - v50} identifies a contract; ordered by v50, the previous and next claims' targets.
    # v40 - v50 carries floating-point noise, and the note doesn't say how to match it. The rounding is chosen on the
    # training labels alone: the coarsest that keeps neighbouring training claims' targets agreeing 95% of the time.
    def neighbours(d):
        b = allrows.copy()
        ok = b[["v22", "v40", "v50"]].notna().all(axis=1)
        b["_contract"] = np.where(ok, b["v22"].astype(str) + "|" + (b["v40"] - b["v50"]).round(d).astype(str), None)
        b = b.sort_values(["_contract", "v50", "ID"], na_position="last", kind="stable")
        inc = b["_contract"].notna()
        g = b[inc].groupby("_contract", sort=False)["target"]  # test rows' targets are NaN, so they give NaN
        b.loc[inc, "prev_claim_target"] = g.shift(1)
        b.loc[inc, "next_claim_target"] = g.shift(-1)
        b.loc[inc, "contract_claims"] = g.transform("size")
        return b.sort_index()

    agreement = {}
    for d in (6, 5, 4, 3, 2, 1):
        r = neighbours(d)
        known = r[(r["_train"] == 1) & r["prev_claim_target"].notna()]
        agreement[d] = {"train_rows_with_a_known_previous_target": len(known),
                        "agreement": round(float((known["prev_claim_target"] == known["target"]).mean()), 4)}
    rounding = min(d for d, a in agreement.items() if a["agreement"] >= 0.95)
    print(f"  contract rounding: {rounding} decimals (agreement {agreement[rounding]['agreement']})")
    allrows = neighbours(rounding)
    ok = allrows["_contract"].notna()
    extra_cols = ["prev_claim_target", "next_claim_target", "contract_claims"]
    base = [col for col in train.columns if col not in ("ID", "target")]
    tr, te = allrows[allrows["_train"] == 1], allrows[allrows["_train"] == 0]
    p_plain = log.fit_predict("plain", "classification", tr[base], y, te[base])
    p_trick = log.fit_predict("with the contract features", "classification", tr[base + extra_cols], y, te[base + extra_cols])
    extra = {"rounding_decimals": rounding, "agreement_by_rounding": agreement,
             "rows_in_a_contract": int(ok.sum()), "test_rows_with_a_neighbour_target":
             int(te[["prev_claim_target", "next_claim_target"]].notna().any(axis=1).sum())}
    if p_plain is not None:
        write("bnp-paribas", "plain", te["ID"], "ID", "PredictedProb", p_plain[:, 1])
        write("bnp-paribas", "trick", te["ID"], "ID", "PredictedProb", p_trick[:, 1])
    log.save(extra)


def santander(log):
    c, train, test = load("santander-transaction")
    y = train["target"]
    var = [col for col in train.columns if col.startswith("var_")]
    # the note: a synthetic test row has no value that is unique in its column (among the test rows)
    unique_in_test = np.zeros(len(test), dtype=bool)
    for col in var:
        vc = test[col].map(test[col].value_counts())
        unique_in_test |= (vc == 1).to_numpy()
    real = test[unique_in_test]
    counted = pd.concat([train[var], real[var]])
    counts = {col: counted[col].value_counts() for col in var}

    def with_counts(df):
        extra = pd.DataFrame({f"{col}_count": df[col].map(counts[col]).fillna(0).astype(int) for col in var}, index=df.index)
        return pd.concat([df[var], extra], axis=1)

    p_plain = log.fit_predict("plain", "classification", train[var], y, test[var])
    p_trick = log.fit_predict("with value counts", "classification", with_counts(train), y, with_counts(test))
    extra = {"real_test_rows": int(unique_in_test.sum()), "synthetic_test_rows": int((~unique_in_test).sum())}
    if p_plain is not None:
        write("santander-transaction", "plain", test["ID_code"], "ID_code", "target", p_plain[:, 1])
        write("santander-transaction", "trick", test["ID_code"], "ID_code", "target", p_trick[:, 1])
    log.save(extra)


def main():
    key, dry = sys.argv[1], "--dry" in sys.argv
    os.environ["TABPFN_TOKEN"] = (pathlib.Path.home() / ".config/priorlabs/token").read_text().strip()  # quotes need it too
    print(f"{key}{' (dry run: no API calls)' if dry else ''}")
    {"prudential": prudential, "bnp-paribas": bnp, "santander-transaction": santander}[key](Log(key, dry))


if __name__ == "__main__":
    main()
