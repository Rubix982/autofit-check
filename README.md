# autofit-check

Checks on the claims made for Autofit, Prior Labs' open-source Claude Code plug-in that runs an agent on top of
their TabPFN-4 table model, launched on 3 December 2026: the launch post ("Autofit by Prior Labs: The agentic data
scientist"), the plug-in's code at commit `d1b77c5` (Autofit 0.1.2), and a LinkedIn post by Prior Labs about it
("open source our Kaggle Grandmaster's full playbook", "world No. 1 on Kaggle", "predictions that beat the TabPFN-4
baseline").

The evidence for "beats the baseline" is a chart of 16 finished Kaggle competitions. For each one, Autofit's agent
was given a short note about the competition, and on 5 of the 13 one-table competitions the note names what the top
teams did. The test here gives plain TabPFN-4 only that trick, with no agent and no Claude, and sends the result to
the same Kaggle leaderboards as a late submission. At Prudential the trick alone takes 1st place on the final private
leaderboard (0.68075, above the winning team's 0.67939); it is a step already built into Autofit.

The write-up is the page in `page/`, built from `results/` by `page/build.py`.

![Places on the final private leaderboards: our plain TabPFN-4, the same with only the note's trick, and Prior Labs' chart for plain TabPFN-4 and Autofit](docs/hero.png)

![Prudential's held-out applicants: TabPFN-4's predictions, the seven boundaries between grades, and the grades they give](docs/cut-points.png)

![Private scores on one axis per competition: ours, and the scores the chart's places take](docs/plain-gap.png)

**For Prior Labs:** [REPORT.md](REPORT.md) has the settings, the results, the observations and the questions in one
place.

## Setup

```sh
uv venv .venv && uv pip install --python .venv/bin/python -r requirements.txt
sh scripts/fetch_sources.sh     # Autofit at the commit read, Prior Labs' two posts and the launch post's chart
```

The Kaggle data isn't in the repository. Accept each competition's rules on kaggle.com, then download it into
`data/<key>/` (`kaggle competitions download -c prudential-life-insurance-assessment`, and so on for
`bnp-paribas-cardif-claims-management` and `santander-customer-transaction-prediction`). The scripts that call the
TabPFN API read the key from the `TABPFN_TOKEN` environment variable; the Kaggle CLI uses `~/.kaggle/access_token`.

## Checks

| | Question | Command | Output |
|---|---|---|---|
| F1 | What does each Kaggle note hand the agent, and how did Autofit do against plain TabPFN-4 on each competition? | `.venv/bin/python -I scripts/f1_notes_and_places.py sources/autofit results/f1_notes_and_places.json` | `results/f1_notes_and_places.json` |
| F2 | Did Philipp Singer reach No. 1 on Kaggle? | `.venv/bin/python -I scripts/f2_kaggle_rank.py results/f2_kaggle_rank.json` | `results/f2_kaggle_rank.json` |
| F3 | What was each competition, by Kaggle's own record, and what shape is its data? | `.venv/bin/python -I scripts/f3_competitions.py` | `results/f3_competitions.json` |
| P1 | Plain TabPFN-4, and plain TabPFN-4 with only the note's trick: where do they place? (TabPFN credits) | `scripts/p1_trick.py <key>`, `scripts/p1_submit.py submit <key> plain` (and `trick`), `scripts/p1_submit.py scores <key>`, `scripts/p1_places.py place <key>` | `results/p1_runs/`, `results/p1_scores/` |
| P1 default | Does the TabPFN client's default setting explain the gap to the chart's plain places? (TabPFN credits) | `scripts/p1_default.py`, then submit and place `prudential default` | `results/p1_runs/prudential-default.json` |
| P2 | Prudential's held-out predictions, kept for the page's cut-points explorer (TabPFN credits) | `scripts/p2_holdout.py` | `results/p2_prudential_holdout.json` |

All Python commands run as `.venv/bin/python -I scripts/...`. The final private leaderboards are rebuilt from Meta
Kaggle the way Autofit's `qa/kaggle.py` does it: `scripts/p1_places.py build` downloads Kaggle's Competitions, Teams
and Submissions tables (about 3.8 GB) and writes one board per competition; `build users` adds the Users and
UserAchievements tables (about 13 GB) for F2.

The paid checks used the free Prior Labs plan: 1,341,694 of its 20,000,000 monthly credits, and no Claude. Before
every fit the script asks the server for a quote and stops if the credits used plus the quote would pass
`CAP_CREDITS` (3,000,000); every fit was charged exactly its quote.

## Known limits

- Three of the 13 competitions were tested: the three where Autofit climbed and the note names a top team's trick.
- Each trick is our reading of the note; the agent may build more from the same note.
- Autofit itself wasn't run (it spends Claude tokens and runs an agent with shell access), so Autofit's places come
  from Prior Labs' chart, which gives places, not scores.
- The chart's plain TabPFN-4 places are well above Autofit's own baseline at all three competitions. Autofit's
  benchmark takes the plain score from an earlier submission on the account; the code that made it isn't in the
  repository. At BNP Paribas and Santander this means the test can't say how much of Autofit's climb the trick explains.
- Meta Kaggle holds no real names. F2 matches the account by its username, `philippsinger`; that it is Philipp
  Singer's comes from H2O.ai's announcement of his No. 1 ranking (26 Feb 2021), recorded in the output.
- TabPFN-4 runs on Prior Labs' servers. If the model behind the API changes, the same request can score differently.

## Licence

MIT for the code and the page (`LICENSE`). `page/img/autofit-session.png` is `plugins/autofit/docs/screenshot.png`
from [PriorLabs/autofit](https://github.com/PriorLabs/autofit), under the Apache License 2.0. Prior Labs' posts and
chart are not in the repository; `scripts/fetch_sources.sh` downloads them.
