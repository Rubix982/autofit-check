"""Build the writeup page from the results: every number on the page comes from here.

    .venv/bin/python -I page/build.py

Reads results/ (the notes and the chart's places, the TabPFN fits, Kaggle's scores and the Meta Kaggle places, and the
Kaggle ranking check when it has run), the notes themselves from the cloned Autofit repository, and a few figures quoted
from Prior Labs' launch post, each with where it is said. Writes page/index.html from page/template.html with the data
embedded as one JSON block.
"""

import json
import math
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
R = ROOT / "results"
REPO = ROOT / "sources" / "autofit"

# Said in Prior Labs' launch post, "Autofit by Prior Labs: The agentic data scientist" (sources/raw, 3 Dec 2026)
QUOTED = {
    "claude_cost_per_run_usd": {"mean": 2.90, "median": 2.64, "low": 1.89, "high": 4.28, "experiments": 40,
                                "words": "Agent usage averaged roughly $2.90 of Claude tokens per 40-experiment run "
                                         "(median $2.64, range $1.89 to $4.28), plus TabPFN API calls"},
    "notes_words": "a brief note summarizing basic facts from the competition description and forum, similar to the "
                   "context a practitioner brings to a dataset",
    "selection_words": "All scores are cross-validation scores on your training data, and the ensemble is chosen on "
                       "those same rows.",
    "seven_of_thirteen_words": "a single forward pass with TabPFN-4 would have taken first place in 7 out of 13 of "
                               "these tabular Kaggle competitions",
    "sources_words": "its description, evaluation, data description and winners pages, and its most voted forum topics "
                     "(solution write-ups first)",
}


def load(name):
    p = R / name
    return json.loads(p.read_text()) if p.exists() else None


def main():
    f1 = load("f1_notes_and_places.json")
    keys = ["prudential", "bnp-paribas", "santander-transaction"]
    tests = {}
    for k in keys:
        runs = load(f"p1_runs/{k}.json")
        places = load(f"p1_scores/{k}-places.json")
        subs = {}
        for s in places["submissions"]:
            d = s["description"]
            v = "default" if "default settings" in d else "trick" if "trick" in d else "plain"
            subs[v] = {"private": s["private"], "place": s["place"]}
        chart = next(n for n in f1["notes"] if n["key"] == k)
        note = (REPO / "qa" / "kaggle" / "notes" / f"{k}.md").read_text()
        tests[k] = {"title": chart["title"], "metric": places["metric"], "higher_is_better": places["higher_is_better"],
                    "teams": places["teams"], "first_place_score": places["first_place_score"], "ours": subs,
                    "chart": {"plain": chart["plain_place"], "autofit": chart["autofit_place"]},
                    "chart_scores": {w: v["score_at_place"] for w, v in places["chart_places"].items()},
                    "note": note, "credits": runs["charged_total"],
                    "run": {k2: v for k2, v in runs.items() if k2 not in ("fits", "key", "dry")},
                    "fits": runs["fits"]}
    default = load("p1_runs/prudential-default.json")
    holdout_run = load("p1_runs/prudential-holdout.json")
    credits = (sum(t["credits"] for t in tests.values()) + (default["charged"] if default else 0)
               + (holdout_run["charged_total"] if holdout_run else 0))
    # every note's text, for the crosstable a reader can click through
    notes = [dict(n, text=(REPO / "qa" / "kaggle" / "notes" / f"{n['key']}.md").read_text()) for n in f1["notes"]]
    # Prudential's held-out predictions: per 0.01-wide bin, how many applicants of each true grade
    h = load("p2_prudential_holdout.json")
    holdout = None
    if h:
        lo, hi = min(c[0] for c in h["counts"]), max(c[0] for c in h["counts"])
        grid = [[0] * len(h["classes"]) for _ in range(hi - lo + 1)]
        for b, g, c in h["counts"]:
            grid[b - lo][h["classes"].index(g)] = c
        holdout = {k2: h[k2] for k2 in ("rows", "bin", "classes", "kappa_rounding", "kappa_cut_points", "cut_points",
                                         "same_cut_points_as_recorded")}
        holdout.update(lo=lo, grid=grid, credits=holdout_run["charged_total"])
    # the No. 1 check: only the ranking fields, not the rest of the profile rows
    kr = load("f2_kaggle_rank.json")
    if kr:
        kr = {"display_name": kr["display_name"], "username": kr.get("username"), "outside_source": kr.get("outside_source"),
              "users": [{f: u.get(f) for f in ("Id", "UserName", "DisplayName", "RegisterDate", "PerformanceTier",
                                               "matched_by")} for u in kr["users"]],
              "achievements": [{f: a.get(f) for f in ("UserId", "AchievementType", "Tier", "TierAchievementDate",
                                                     "CurrentRanking", "HighestRanking", "TotalGold", "TotalSilver",
                                                     "TotalBronze")} for a in kr["achievements"]]}
    n, k = f1["single_table"], f1["autofit_better"]
    binom = [math.comb(n, i) / 2 ** n for i in range(n + 1)]
    commit = (ROOT / "sources" / "autofit_commit.txt").read_text().split()
    data = {
        "notes": notes, "holdout": holdout, "by_note": f1["by_note"], "single_table": n, "autofit_better": k,
        "p_coin": f1["p_at_least_that_many_if_a_coin_flip"], "binom": binom, "plain_first": f1["plain_first"],
        "tests": tests, "default_prudential": default, "credits_used": credits, "credits_free": 20_000_000,
        "credits_cap": 3_000_000, "quoted": QUOTED, "repo": {"commit": commit[0][:7], "date": commit[1][:10],
        "version": "0.1.2"}, "kaggle_rank": kr,
        "submissions": load("p1_submissions.json"), "competitions": load("f3_competitions.json"),
    }
    tpl = (ROOT / "page" / "template.html").read_text()
    blob = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    assert tpl.count("/*DATA*/") == 1
    (ROOT / "page" / "index.html").write_text(tpl.replace("/*DATA*/", blob))
    print(f"page/index.html: {len(tests)} tests, {credits:,} credits, Kaggle rank check "
          f"{'in' if data['kaggle_rank'] else 'not yet run'}")


if __name__ == "__main__":
    main()
