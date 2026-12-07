"""Send a submission file to Kaggle as a late submission, and read back the scores Kaggle gave it.

    .venv/bin/python -I scripts/p1_submit.py submit prudential plain
    .venv/bin/python -I scripts/p1_submit.py scores prudential

Uses the Kaggle CLI with the account's token (~/.kaggle/access_token). `submit` sends data/subs/<key>-<variant>.csv
with a description naming the variant ("plain TabPFN-4 ..." or "TabPFN-4 + the note's trick ..."), and records it in
results/p1_submissions.json. `scores` lists the account's submissions to the competition with their public and
private scores (finished competitions score late submissions on both) and saves them in results/p1_scores/<key>.json.
"""

import csv
import io
import json
import pathlib
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
KAGGLE = str(ROOT / ".venv" / "bin" / "kaggle")
COMP = json.loads((ROOT / "sources/autofit/qa/kaggle/competitions.json").read_text())
DESCRIPTION = {
    "plain": "plain TabPFN-4 (autofit-check: Autofit's baseline model, no agent)",
    "trick": "TabPFN-4 + the note's trick (autofit-check: no agent)",
    "default": "plain TabPFN-4, the client's default settings (autofit-check: no agent)",
}


def submit(key, variant):
    path = ROOT / "data" / "subs" / f"{key}-{variant}.csv"
    slug = COMP[key]["slug"]
    out = subprocess.run([KAGGLE, "competitions", "submit", "-c", slug, "-f", str(path), "-m", DESCRIPTION[variant]],
                         capture_output=True, text=True)
    print(out.stdout.strip() or out.stderr.strip())
    log = ROOT / "results" / "p1_submissions.json"
    rows = json.loads(log.read_text()) if log.exists() else []
    rows.append({"key": key, "variant": variant, "slug": slug, "file": str(path.relative_to(ROOT)),
                 "description": DESCRIPTION[variant], "sent_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                 "cli": (out.stdout.strip() or out.stderr.strip())[:300], "ok": out.returncode == 0})
    log.write_text(json.dumps(rows, indent=1))
    return out.returncode == 0


def scores(key):
    slug = COMP[key]["slug"]
    out = subprocess.run([KAGGLE, "competitions", "submissions", "-c", slug, "--csv"], capture_output=True, text=True)
    rows = list(csv.DictReader(io.StringIO(out.stdout)))
    mine = [r for r in rows if "autofit-check" in r.get("description", "")]
    folder = ROOT / "results" / "p1_scores"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{key}.json").write_text(json.dumps(mine, indent=1))
    for r in mine:
        print(f"  {r.get('date', '')}  {r.get('status', ''):>10}  public {r.get('publicScore', '')}  private {r.get('privateScore', '')}  {r.get('description', '')}")
    return mine


if __name__ == "__main__":
    what, key = sys.argv[1], sys.argv[2]
    if what == "submit":
        sys.exit(0 if submit(key, sys.argv[3]) else 1)
    scores(key)
