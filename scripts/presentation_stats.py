"""Descriptive statistics shown on the "Signal or noise?" slide of presentation.html.

Reads the archived outcomes directly from the study ZIP; nothing is extracted,
no model is called and no file is written. Run from the repository root:

    python scripts/presentation_stats.py

These numbers are descriptive. The paired family bootstrap in
experiments/three_arm_analysis.py remains the study's inferential analysis.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import zipfile

DEFAULT_ZIP = Path("studies/codeforces-20261124/data.zip")
CONDITIONS = {"baseline": "Baseline", "verifier": "Optional", "guided_verifier": "Instructed"}
PLANNED_REPETITIONS = range(1, 6)  # five repetitions were planned before the run


def load_results(path: Path) -> list[dict]:
    with zipfile.ZipFile(path) as archive:
        return json.loads(archive.read("combined-results.json"))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--data", type=Path, default=DEFAULT_ZIP, help="study data ZIP")
    args = parser.parse_args()

    runs = [run for run in load_results(args.data) if run["phase"] == "main"]
    passed = Counter()
    total = Counter()
    by_family: dict[str, Counter] = defaultdict(Counter)
    for run in runs:
        key = (run["condition"], run["repetition"])
        passed[key] += bool(run["hidden_passed"])
        total[key] += 1
        by_family[run["family_id"]][run["condition"]] += bool(run["hidden_passed"])

    repetitions = sorted({run["repetition"] for run in runs})
    print("Passed tasks per repetition (out of 100)")
    print("rep  " + "  ".join(f"{name:>10}" for name in CONDITIONS.values()))
    for rep in repetitions:
        print(f"{rep:>3}  " + "  ".join(f"{passed[(c, rep)]:>10}" for c in CONDITIONS))

    higher = sum(passed[("guided_verifier", r)] > passed[("baseline", r)] for r in repetitions)
    tied = sum(passed[("guided_verifier", r)] == passed[("baseline", r)] for r in repetitions)
    lower = len(repetitions) - higher - tied
    print(f"\nInstructed vs baseline by repetition: {higher} higher, {tied} tied, {lower} lower")

    for condition in ("verifier", "guided_verifier"):
        better = sum(f[condition] > f["baseline"] for f in by_family.values())
        worse = sum(f[condition] < f["baseline"] for f in by_family.values())
        same = len(by_family) - better - worse
        print(
            f"{CONDITIONS[condition]} vs baseline by family (passes over 8 repetitions): "
            f"{better} more, {worse} fewer, {same} equal"
        )

    ceiling = sum(all(f[c] == len(repetitions) for c in CONDITIONS) for f in by_family.values())
    print(f"Families solved in every run of every condition: {ceiling} / {len(by_family)}")

    def accuracy(condition: str, reps) -> float:
        reps = list(reps)
        return 100 * sum(passed[(condition, r)] for r in reps) / sum(total[(condition, r)] for r in reps)

    planned = [r for r in repetitions if r in PLANNED_REPETITIONS]
    added = [r for r in repetitions if r not in PLANNED_REPETITIONS]
    for label, reps in (("Planned repetitions 1-5", planned), ("Added repetitions 6-8", added)):
        base, inst = accuracy("baseline", reps), accuracy("guided_verifier", reps)
        print(f"{label}: baseline {base:.2f}%, instructed {inst:.2f}%, difference {inst - base:+.2f} pp")


if __name__ == "__main__":
    main()
