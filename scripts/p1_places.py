"""Final private leaderboards from Meta Kaggle, and where a score would place on them.

    .venv/bin/python -I scripts/p1_places.py build                 # once: download Meta Kaggle tables, write boards
    .venv/bin/python -I scripts/p1_places.py place prudential      # place this account's autofit-check submissions
                                                                   # and record the score at each of the chart's places

The same method as Autofit's own `qa/kaggle.py leaderboards`, so places compare with the launch post's chart: each
team's final private rank and the full-precision private score of the submission that set it, from Meta Kaggle's
Competitions, Teams and Submissions tables (benchmark teams left out). A score's place is the number of teams with
a strictly better score, plus one (ties share the better place), as in `qa/kaggle.py rank()`.

`build` also keeps Meta Kaggle's Users and UserAchievements tables, for the check of the "world No. 1" claim
(scripts/f2_kaggle_rank.py). The large Submissions table is deleted after the boards are written.
"""

import csv
import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
META = ROOT / "data" / "meta-kaggle"
BOARDS = ROOT / "data" / "leaderboards"
KAGGLE = str(ROOT / ".venv" / "bin" / "kaggle")
COMP = json.loads((ROOT / "sources/autofit/qa/kaggle/competitions.json").read_text())


def rows(path):
    with path.open(newline="", encoding="utf-8-sig") as f:
        yield from csv.DictReader(f)


def fetch(table):
    if (META / table).exists():
        return
    META.mkdir(parents=True, exist_ok=True)
    subprocess.run([KAGGLE, "datasets", "download", "kaggle/meta-kaggle", "-f", table, "-p", str(META), "--unzip"], check=True)
    if not (META / table).exists():  # an older CLI leaves <table>.zip
        subprocess.run(["unzip", "-oq", str(META / f"{table}.zip"), "-d", str(META)], check=True)
        (META / f"{table}.zip").unlink()


def build():
    for t in ("Competitions.csv", "Teams.csv", "Submissions.csv"):  # Users and UserAchievements: `build users`
        fetch(t)
        print(f"  {t}: {(META / t).stat().st_size:,} bytes")
    slugs = {c["slug"].lower(): c["slug"] for c in COMP.values()}
    ids = {r["Id"]: slugs[r["Slug"].lower()] for r in rows(META / "Competitions.csv") if r["Slug"].lower() in slugs}
    teams = {r["PrivateLeaderboardSubmissionId"]: (ids[r["CompetitionId"]], r) for r in rows(META / "Teams.csv")
             if r["CompetitionId"] in ids and r["IsBenchmark"] != "True" and r["PrivateLeaderboardRank"]
             and r["PrivateLeaderboardSubmissionId"]}
    boards = {s: [] for s in ids.values()}
    for r in rows(META / "Submissions.csv"):
        if r["Id"] in teams and r["PrivateScoreFullPrecision"]:
            slug, team = teams[r["Id"]]
            boards[slug].append((int(team["PrivateLeaderboardRank"]), team["TeamName"], float(r["PrivateScoreFullPrecision"])))
    BOARDS.mkdir(parents=True, exist_ok=True)
    for slug, board in boards.items():
        with (BOARDS / f"{slug}.csv").open("w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["Rank", "TeamName", "Score"])
            w.writerows(sorted(board))
        print(f"  {slug}: {len(board)} teams")
    (META / "Submissions.csv").unlink()


def board(slug):
    return [(int(r["Rank"]), r["TeamName"], float(r["Score"])) for r in rows(BOARDS / f"{slug}.csv")]


def place(score, scores, higher):
    return sum((s > score) if higher else (s < score) for s in scores) + 1


def place_submissions(key):
    c = COMP[key]
    b = board(c["slug"])
    scores = [s for _, _, s in b]
    best = max(scores) if c["higher_is_better"] else min(scores)
    subs = json.loads((ROOT / "results" / "p1_scores" / f"{key}.json").read_text())
    chart = next(n for n in json.loads((ROOT / "results" / "f1_notes_and_places.json").read_text())["notes"]
                 if n["key"] == key)
    at = {r: s for r, _, s in b}  # the score of the team at each rank: what a place on the chart takes
    out = {"key": key, "slug": c["slug"], "metric": c["metric"], "higher_is_better": c["higher_is_better"],
           "teams": len(b), "first_place_score": best, "submissions": [],
           "chart_places": {who: {"place": chart[f"{who}_place"], "score_at_place": at.get(chart[f"{who}_place"])}
                            for who in ("plain", "autofit")}}
    for s in subs:
        if not s.get("privateScore"):
            continue
        v = float(s["privateScore"])
        out["submissions"].append({"description": s["description"], "private": v,
                                   "place": place(v, scores, c["higher_is_better"])})
    (ROOT / "results" / "p1_scores" / f"{key}-places.json").write_text(json.dumps(out, indent=1))
    print(f"{key}: {len(b)} teams; 1st place scored {best}")
    for s in out["submissions"]:
        print(f"  #{s['place']:<5} private {s['private']}  {s['description']}")
    return out


if __name__ == "__main__":
    if sys.argv[1] == "build" and sys.argv[2:] == ["users"]:
        for t in ("Users.csv", "UserAchievements.csv"):
            fetch(t)
            print(f"  {t}: {(META / t).stat().st_size:,} bytes")
    elif sys.argv[1] == "build":
        build()
    else:
        place_submissions(sys.argv[2])
