"""Philipp Singer's Kaggle rankings, from Kaggle's own Meta Kaggle data.

    .venv/bin/python -I scripts/f2_kaggle_rank.py results/f2_kaggle_rank.json

The post says "Philipp Singer reached world No. 1 on Kaggle". Meta Kaggle's UserAchievements table holds, for every
user and each kind of ranking (Competitions, Datasets, Notebooks, Discussion), the tier, the current ranking and the
highest ranking reached. Meta Kaggle holds no real names, only a username and a display name. No account has the
display name "Philipp Singer"; the account with the username "philippsinger" shows the display name "Psi". The
script lists every account matching either the display name or that username, and records which field matched,
so a wrong match shows. That the account is his is not in Meta Kaggle: the page says so, and cites H2O.ai's
announcement of his No. 1 ranking (26 Feb 2021) as the outside source.

Needs data/meta-kaggle/Users.csv and UserAchievements.csv (downloaded by `p1_places.py build users`). The
achievements table is about 10 GB, so each line's user id is checked before the line is parsed.
"""

import csv
import io
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
META = ROOT / "data" / "meta-kaggle"
NAME = "Philipp Singer"
USERNAME = "philippsinger"
USER_FIELDS = ("Id", "UserName", "DisplayName", "RegisterDate", "PerformanceTier")  # not Country or the rest


def main(out):
    users = []
    with (META / "Users.csv").open(newline="", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            by = [w for w, hit in (("display name", r.get("DisplayName", "").strip().lower() == NAME.lower()),
                                   ("username", r.get("UserName", "").strip().lower() == USERNAME)) if hit]
            if by:
                users.append({**{k: r.get(k) for k in USER_FIELDS}, "matched_by": by})
    ids = {u["Id"] for u in users}
    keys = {f'"{i}"' for i in ids} | ids
    ach = []
    with (META / "UserAchievements.csv").open(newline="", encoding="utf-8-sig") as f:
        header = next(csv.reader([f.readline()]))
        for line in f:
            if line.split(",", 2)[1] in keys:
                ach.append(dict(zip(header, next(csv.reader(io.StringIO(line))))))
    res = {"display_name": NAME, "username": USERNAME, "users": users, "achievements": ach,
           "meta_kaggle_files": {f: (META / f).stat().st_mtime for f in ("Users.csv", "UserAchievements.csv")},
           "outside_source": {"what": "H2O.ai Data Scientist #1 In Kaggle Rankings", "date": "2021-02-26",
                              "url": "https://salestechstar.com/?p=119439",
                              "words": "H2O.ai is proud to announce that employee Philipp Singer has won his place as "
                                       "the #1 Kaggle Grandmaster in the world."}}
    pathlib.Path(out).write_text(json.dumps(res, indent=1))
    for u in users:
        print(f"user {u['Id']} {u['UserName']} ({u['DisplayName']}) registered {u['RegisterDate']} tier "
              f"{u['PerformanceTier']}, matched by {' and '.join(u['matched_by'])}")
        for a in (x for x in ach if x["UserId"] == u["Id"]):
            print(f"  {a['AchievementType']:12s} tier {a.get('Tier')}  current {a.get('CurrentRanking') or '-'}  "
                  f"highest {a.get('HighestRanking') or '-'}  gold {a.get('TotalGold')} silver {a.get('TotalSilver')} "
                  f"bronze {a.get('TotalBronze')}  tier since {a.get('TierAchievementDate')}")


if __name__ == "__main__":
    main(sys.argv[1])
