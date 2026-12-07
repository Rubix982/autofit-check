"""What each Kaggle competition was, for the page's introduction: Kaggle's own record, and the shape of the data.

    .venv/bin/python -I scripts/f3_competitions.py

Reads Meta Kaggle's Competitions table (data/meta-kaggle, fetched by p1_places.py) for every competition in Autofit's
QA list: title, Kaggle's one-line subtitle, dates, prize, teams, entrants, submissions and metric. For the three we
tested it also reads the training and test files (data/<key>) for their size, and counts the target: Prudential's
risk grades, and the share of 1s for BNP Paribas and Santander. Prudential's columns are grouped by name
(Medical_Keyword_1 .. 48 is one group). Only counts and names are written, no rows.

Writes results/f3_competitions.json.
"""

import collections
import json
import pathlib
import re

import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent.parent
COMP = json.loads((ROOT / "sources/autofit/qa/kaggle/competitions.json").read_text())
TESTED = {"prudential": "Response", "bnp-paribas": "target", "santander-transaction": "target"}
FIELDS = ["Title", "Subtitle", "HostSegmentTitle", "EnabledDate", "DeadlineDate", "RewardType", "RewardQuantity",
          "TotalTeams", "TotalCompetitors", "TotalSubmissions", "EvaluationAlgorithmName"]


def main():
    meta = pd.read_csv(ROOT / "data/meta-kaggle/Competitions.csv", usecols=["Slug"] + FIELDS, dtype=str)
    meta["slug"] = meta["Slug"].str.lower()
    out = {}
    for key, c in COMP.items():
        row = meta[meta["slug"] == c["slug"].lower()]
        if row.empty:
            continue
        r = row.iloc[0]
        rec = {f: (None if pd.isna(r[f]) else r[f]) for f in FIELDS}
        rec["slug"] = c["slug"]
        for f in ("EnabledDate", "DeadlineDate"):
            if rec[f]:
                rec[f] = pd.to_datetime(rec[f], format="%m/%d/%Y %H:%M:%S").strftime("%Y-%m-%d")
        if key in TESTED:
            train = pd.read_csv(ROOT / "data" / key / c["train_file"])
            test = pd.read_csv(ROOT / "data" / key / c["test_file"], usecols=[0])
            y = train[TESTED[key]]
            rec["train_rows"], rec["test_rows"], rec["columns"] = len(train), len(test), train.shape[1] - 2
            if key == "prudential":
                rec["grades"] = {str(int(g)): int(n) for g, n in y.value_counts().sort_index().items()}
                groups = collections.Counter(re.sub(r"_\d+$", "", col) for col in train.columns if col not in ("Id", "Response"))
                rec["column_groups"] = dict(groups)
            else:
                rec["share_of_ones"] = round(float(y.mean()), 4)
        out[key] = rec
    path = ROOT / "results" / "f3_competitions.json"
    path.write_text(json.dumps(out, indent=1, ensure_ascii=False))
    for k in TESTED:
        r = out[k]
        print(f"{k}: {r['Title']} | {r['Subtitle']} | {r['EnabledDate']} to {r['DeadlineDate']} | {r['RewardType']} "
              f"{r['RewardQuantity']} | {r['TotalTeams']} teams | {r['train_rows']:,} train, {r['test_rows']:,} test, "
              f"{r['columns']} columns")
    print(json.dumps(out["prudential"].get("column_groups")), json.dumps(out["prudential"].get("grades")))
    print(f"{len(out)} competitions written")


if __name__ == "__main__":
    main()
