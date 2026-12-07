"""What the agent was told about each Kaggle competition, and where Autofit placed against plain TabPFN-4.

    .venv/bin/python -I scripts/f1_notes_and_places.py sources/autofit results/f1_notes_and_places.json

The notes are Autofit's own QA files (`qa/kaggle/notes/<key>.md`), which every Kaggle run gave the agent as
`competition-notes.md`. `qa/kaggle.py` says they are short briefs written from each competition's description,
evaluation and data pages, its winners pages, and its most voted forum topics, solution write-ups first.

Each note is labelled by what it hands over, with the words the label rests on:
  winners  names a trick or a choice as what top teams did, or a "magic feature"
  data     states a fact about the data, without saying it is what won
  task     describes the task and the metric only
The places are read from the launch post's chart (`sources/raw/images/autofit-kaggle-leaderboard.png`, SHA-256 in
`sources/raw/SHA256SUMS`): final private leaderboard place of one late submission each, plain TabPFN-4 and Autofit
after 40 experiments. Where both are 1st (or 2nd), the chart says only whether Autofit's score was better or
"slightly lower".
"""

import json
import math
import pathlib
import re
import sys

# (key, label, the words the label rests on)
LABELS = {
    "prudential": ("winners", "Every top solution did this."),
    "bnp-paribas": ("winners", "**Magic feature:**"),
    "santander-transaction": ("winners", "**Magic feature:**"),
    "allstate": ("winners", "The top teams trained on a transformed target"),
    "porto-seguro": ("winners", "most top teams dropped all of them"),
    "dont-get-kicked": ("data", "the train/test split is not random"),
    "give-me-some-credit": ("data", "some rows hold the codes 96 or 98"),
    "mercedes": ("data", "`ID` is sequential, likely in time order, and carries signal"),
    "santander-satisfaction": ("data", "`var38` holds one placeholder value"),
    "amazon-access": ("data", "every column is a categorical ID"),
    "bioresponse": ("task", None),
    "homesite": ("task", None),
    "otto": ("task", None),
    "home-depot": ("winners", "The strongest features are how many words of the search term appear"),
    "recruit-restaurant": ("winners", "Each restaurant's typical visitors per day of week is the strongest feature."),
    "rossmann": ("winners", "common practice is to train on days with sales and on the log of `Sales`"),
}

# (plain TabPFN-4 place, Autofit place, Autofit's score against plain's), read from the chart
PLACES = {
    "allstate": (1, 1, "better"), "bioresponse": (1, 1, "better"), "homesite": (1, 1, "better"),
    "otto": (1, 1, "better"), "dont-get-kicked": (1, 1, "better"), "porto-seguro": (2, 2, "better"),
    "give-me-some-credit": (1, 1, "lower"), "mercedes": (1, 1, "lower"), "santander-satisfaction": (1, 1, "lower"),
    "bnp-paribas": (46, 1, "better"), "amazon-access": (74, 5, "better"),
    "santander-transaction": (82, 54, "better"), "prudential": (202, 1, "better"),
    "recruit-restaurant": (None, 1, None), "home-depot": (None, 15, None), "rossmann": (None, 96, None),
}


def tail_at_least(k, n):
    """P(at least k of n) for a fair coin."""
    return sum(math.comb(n, i) for i in range(k, n + 1)) / 2 ** n


def main(repo, out):
    notes_dir = pathlib.Path(repo) / "qa" / "kaggle" / "notes"
    rows = []
    for f in sorted(notes_dir.glob("*.md")):
        key, text = f.stem, f.read_text()
        label, words = LABELS[key]
        assert words is None or words in text, (key, words)  # the label's evidence is in the note, word for word
        heads = re.findall(r"^- \*\*([^*]+?):?\*\*", text, flags=re.M)
        plain, auto, vs = PLACES[key]
        rows.append({"key": key, "title": text.splitlines()[0].lstrip("# ").strip(), "words": len(text.split()),
                     "sections": heads, "label": label, "evidence": words,
                     "plain_place": plain, "autofit_place": auto, "autofit_vs_plain": vs})
    single = [r for r in rows if r["plain_place"] is not None]
    better = [r for r in single if r["autofit_vs_plain"] == "better"]
    groups = {}
    for lab in ("winners", "data", "task"):
        g = [r for r in single if r["label"] == lab]
        groups[lab] = {"competitions": [r["key"] for r in g], "better": sum(r["autofit_vs_plain"] == "better" for r in g),
                       "climbed": [f"{r['key']} #{r['plain_place']} -> #{r['autofit_place']}" for r in g
                                   if r["autofit_place"] < r["plain_place"]]}
    res = {"single_table": len(single), "autofit_better": len(better),
           "p_at_least_that_many_if_a_coin_flip": round(tail_at_least(len(better), len(single)), 4),
           "plain_first": sum(r["plain_place"] == 1 for r in single),
           "by_note": groups, "notes": rows}
    pathlib.Path(out).write_text(json.dumps(res, indent=1, ensure_ascii=False))
    print(f"Autofit better on {len(better)} of {len(single)}; a fair coin gives that many or more with p = "
          f"{res['p_at_least_that_many_if_a_coin_flip']}. Plain TabPFN-4 1st on {res['plain_first']} of {len(single)}.")
    for lab, g in groups.items():
        print(f"  {lab:8s} {g['better']} of {len(g['competitions'])} better; climbs: {g['climbed']}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
