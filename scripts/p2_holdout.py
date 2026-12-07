"""Prudential's held-out predictions, kept this time, for the page's cut-points explorer.

    .venv/bin/python -I scripts/p2_holdout.py          # one metered fit, the same one p1_trick.py made first
    .venv/bin/python -I scripts/p2_holdout.py --dry    # its quoted cost only

p1_trick.py fitted plain TabPFN-4 on four fifths of Prudential's training rows and predicted the other fifth, to tune
the cut points between grades, but kept only the cut points. This repeats that fit exactly (the same rows, by the
same seed, through the same cost guard) and keeps the predictions, so the page can let a reader move the cut points
and see the score change.

Writes results/p2_prudential_holdout.json: the held-out predictions counted in bins 0.01 wide by true grade (enough to
recompute the score for any cut points on that grid), the score of rounding and of Autofit's cut points on these rows,
and whether `fit_cut_points` on these predictions gives the cut points p1_trick.py recorded.
"""

import json
import sys

import numpy as np

import p1_trick as p1

BIN = 0.01


def kappa(y, g, classes):
    """Quadratic weighted kappa, as Kaggle scored Prudential."""
    k = len(classes)
    yi, gi = np.searchsorted(classes, y), np.searchsorted(classes, g)
    obs = np.zeros((k, k))
    np.add.at(obs, (yi, gi), 1)
    w = (np.subtract.outer(np.arange(k), np.arange(k)) ** 2) / (k - 1) ** 2
    exp = np.outer(obs.sum(1), obs.sum(0)) / obs.sum()
    return 1 - (w * obs).sum() / (w * exp).sum()


def main(dry):
    from autofit.core.postprocess import fit_cut_points
    c, train, test = p1.load("prudential")
    y = train["Response"].astype(float)
    X = train.drop(columns=["Id", "Response"])
    classes = np.sort(y.unique())
    rng = np.random.default_rng(p1.SEED)
    val = rng.random(len(X)) < 0.2  # the split p1_trick.py drew
    log = p1.Log("prudential-holdout", dry)
    p_val = log.fit_predict("held-out fold, predictions kept", "regression", X[~val], y[~val], X[val])
    log.save({})
    if p_val is None:
        return
    y_val = y[val].to_numpy()
    cuts = fit_cut_points(p_val, y_val, classes)
    recorded = json.loads((p1.RUNS / "prudential.json").read_text())["cut_points"]
    nearest = classes[np.abs(p_val[:, None] - classes[None, :]).argmin(axis=1)]
    graded = classes[np.searchsorted(cuts, p_val, side="right")]
    b = np.floor(p_val / BIN).astype(int)
    cells = {}
    for bi, g in zip(b.tolist(), y_val.astype(int).tolist()):
        cells[(bi, g)] = cells.get((bi, g), 0) + 1
    out = {
        "rows": int(val.sum()), "bin": BIN, "classes": classes.astype(int).tolist(),
        "counts": [[bi, g, n] for (bi, g), n in sorted(cells.items())],
        "kappa_rounding": kappa(y_val, nearest, classes), "kappa_cut_points": kappa(y_val, graded, classes),
        "cut_points": cuts.tolist(), "cut_points_recorded": recorded,
        "same_cut_points_as_recorded": bool(np.allclose(cuts, recorded, atol=1e-9)),
        "prediction_range": [float(p_val.min()), float(p_val.max())],
    }
    (p1.ROOT / "results" / "p2_prudential_holdout.json").write_text(json.dumps(out, indent=1))
    print(f"  {out['rows']:,} held-out rows; kappa rounding {out['kappa_rounding']:.4f}, cut points "
          f"{out['kappa_cut_points']:.4f}; same cut points as recorded: {out['same_cut_points_as_recorded']}")


if __name__ == "__main__":
    main("--dry" in sys.argv[1:])
