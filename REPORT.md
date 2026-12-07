# Autofit check: a report for Prior Labs

From an independent check of Autofit 0.1.2 (commit `d1b77c5`) and its launch post, 7 December 2026. Everything below
can be rerun from this repository; the commands are in the README.

## What was done

Autofit's Kaggle benchmark gives the agent a note on each competition (`qa/kaggle/notes/<key>.md`). On 5 of the 13
one-table competitions the note names what the top teams did. We took the three competitions where Autofit climbed
and the note names a top team's trick, and made two late submissions to each, with no agent and no Claude:

- **plain**: Autofit's own baseline model, `get_model()` (TabPFN-4, `v4_default`, 4 estimators, seed 0), on the
  table as it is, without its ID column;
- **trick**: the same model with only the note's trick, written from the note's words, with every choice the note
  leaves open made on training rows only.

Places are counted on the final private leaderboards rebuilt from Meta Kaggle, as `qa/kaggle.py` does.

## Results

| Competition (teams) | Plain, ours | Plain + the note's trick | Chart: plain TabPFN-4 | Chart: Autofit |
|---|---|---|---|---|
| Prudential (2,610), kappa | #1,360 (0.64623) | **1st** (0.68075; the winning team had 0.67939) | #202 (takes about 0.67133) | 1st |
| BNP Paribas (2,920), log loss | #598 (0.44995) | #94 (0.44400) | #46 (about 0.43990) | 1st |
| Santander Transaction (8,751), AUC | #4,623 (0.89708) | #3,926 (0.89866) | #82 (about 0.91927) | #54 |

The Prudential trick is Autofit's own step: regression on the grade, then `fit_cut_points` on held-out predictions.
Its test script frames Prudential with that step, so the agent did not need the note to find it.

## Observations

1. **At Prudential, one step built into Autofit reaches 1st without the agent.** From a weaker starting point than
   the chart's (#1,360 against #202), the cut points alone score above the winning team.
2. **The notes hand over the winners' tricks.** The launch post describes them as "a brief note summarizing basic
   facts from the competition description and forum"; `qa/kaggle.py` says they are written from each competition's
   winners pages and most voted forum topics, "solution write-ups first". 3 of Autofit's 4 climbs had such a note.
   Plain TabPFN-4 got no note.
3. **The chart's plain TabPFN-4 scores well above Autofit's own baseline.** At all three competitions, by 0.025 in
   kappa, 0.010 in log loss and 0.022 in AUC. The TabPFN client's default settings gave the same score as
   Autofit's baseline at Prudential, so the setting isn't the explanation. `qa/kaggle.py benchmark` takes the plain
   score from "the account's newest earlier submission described as `plain TabPFN-4`", and the code that made it
   isn't in the repository.
4. **7 or 8 of 13?** The launch post says a single forward pass "would have taken first place in 7 out of 13 of these
   tabular Kaggle competitions"; the post's chart shows plain TabPFN-4 1st on 8 of the 13.
5. **Only places are published.** Where both are 1st, the chart says only whether Autofit scored better or slightly
   lower, so how much Autofit added there can't be read from it.
6. **The validation harness does what the post says.** The split is checked against `_cv_config.json` before every
   experiment, features are fitted per fold, and the blend is chosen and scored on the same out-of-fold rows, as the
   post states. The check compares against a file the agent can write to, so it catches accidents rather than an agent
   set on changing the split.
7. **"World No. 1"** holds by Kaggle's own data, for the account `philippsinger` (competitions ranking: highest 1,
   now 73). Meta Kaggle holds no real names; the match is by username.

## Questions

1. How were the chart's plain TabPFN-4 submissions made: which code, settings, model version and date? Could that
   code go into the repository, so the baseline can be rebuilt?
2. Could the benchmark publish private scores for both columns, not only places?
3. Would you run the five competitions whose notes name a top team's trick again with task-only notes (the kind the
   three "task only" competitions got), to show how much of each climb the agent finds by itself?
4. Which is right for plain TabPFN-4 at 1st place, 7 of 13 or 8 of 13?

## Cost of this check

1,341,694 TabPFN credits on the free plan (20,000,000 a month); no Claude tokens. Seven late submissions on Kaggle.
