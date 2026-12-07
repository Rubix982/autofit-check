"""Plain TabPFN-4 with the TabPFN client's own defaults, against Autofit's baseline settings.

    .venv/bin/python -I scripts/p1_default.py prudential
    .venv/bin/python -I scripts/p1_default.py santander-transaction

Our first "plain" submissions used Autofit's baseline model (`get_model`: 4 estimators, `paper_version=True`,
`ignore_pretraining_limits=True`, TabPFN's feature expansion turned off). On the public leaderboards they placed far
below the places the launch post's chart gives plain TabPFN-4 (Prudential #1,403 against #202, Santander #5,087
against #82). This fits the same table with `TabPFNClassifier()` / `TabPFNRegressor()` left at the client's
defaults (the server resolves them to 4 estimators too, so the quote is the same), seed 0, and writes
data/subs/<key>-default.csv. The cost guard is p1_trick.py's: a quote first, and a stop past CAP_CREDITS.
"""

import json
import os
import pathlib
import sys
import time

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import p1_trick as t  # noqa: E402


def main(key):
    os.environ["TABPFN_TOKEN"] = (pathlib.Path.home() / ".config/priorlabs/token").read_text().strip()
    from tabpfn_client import TabPFNClassifier, TabPFNRegressor
    c, train, test = t.load(key)
    target, id_col = c["target"], c["id_column"]
    X, y, Xt = train.drop(columns=[id_col, target]), train[target], test.drop(columns=[id_col])
    if key == "santander-transaction":
        X, Xt = X[[col for col in X.columns if col.startswith("var_")]], Xt[[col for col in Xt.columns if col.startswith("var_")]]
    units = t.quote(len(X), len(Xt), X.shape[1])
    before = t.used()
    print(f"{key}: fit {len(X):,} x {X.shape[1]}, predict {len(Xt):,}; quoted {units:,} credits; used so far {before:,}")
    if before + units > t.CAP_CREDITS:
        sys.exit(f"stop: would pass the cap of {t.CAP_CREDITS:,}")
    t0 = time.perf_counter()
    if c["submission"] == "grade":
        m = TabPFNRegressor(random_state=t.SEED)
        m.fit(X, y.astype(float))
        p = np.asarray(m.predict(Xt))
        classes = np.sort(y.unique()).astype(float)
        values = classes[np.abs(p[:, None] - classes[None, :]).argmin(axis=1)].astype(int)
        col = target
    else:
        m = TabPFNClassifier(random_state=t.SEED)
        m.fit(X, y)
        values = np.asarray(m.predict_proba(Xt))[:, 1]
        col = "PredictedProb" if key == "bnp-paribas" else "target"
    secs = round(time.perf_counter() - t0, 1)
    after = t.used()
    t.write(key, "default", test[id_col], id_col, col, values)
    rec = {"key": key, "settings": "TabPFN client defaults, random_state 0", "quoted": units,
           "charged": after - before, "seconds": secs}
    (t.RUNS / f"{key}-default.json").write_text(json.dumps(rec, indent=1))
    print(f"  done in {secs} s; charged {after - before:,} credits")


if __name__ == "__main__":
    main(sys.argv[1])
