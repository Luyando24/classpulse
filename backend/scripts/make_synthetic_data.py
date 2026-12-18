"""Generate the synthetic grade dataset used to develop and test the pipeline.

Results obtained on synthetic data must never be presented as real-world performance.
"""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

SUBJECTS = ["Mathematics", "English", "Science", "History"]
N_STUDENTS = 400
N_TERMS = 4
N_ASSESS = 8  # assessments per subject per term


def generate(seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    rows = []
    for sid in range(1, N_STUDENTS + 1):
        ability = rng.normal(58, 14)
        attend = np.clip(rng.normal(0.9, 0.08), 0.5, 1.0)
        for term in range(1, N_TERMS + 1):
            for subj in SUBJECTS:
                subj_effect = rng.normal(0, 6)
                trend = rng.normal(0, 1.2)
                base = ability + subj_effect
                pcts = []
                for k in range(N_ASSESS):
                    p = base + trend * k + rng.normal(0, 7)
                    pcts.append(float(np.clip(p, 0, 100)))
                final = float(np.clip(np.mean(pcts) + trend * 2 + rng.normal(0, 4), 0, 100))
                for k, p in enumerate(pcts):
                    rows.append(
                        {
                            "student_id": sid,
                            "term": term,
                            "subject": subj,
                            "assess_idx": k,
                            "pct": round(p, 1),
                            "attendance": round(attend, 3),
                            "final_pct": round(final, 1),
                        }
                    )
    return pd.DataFrame(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default="data/synthetic_grades.csv")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    df = generate(args.seed)
    df.to_csv(out, index=False)
    below = (df.drop_duplicates(["student_id", "term", "subject"]).final_pct < 50).mean()
    print(df.shape, f"rows saved to {out}")
    print("Share of student-subject-terms below 50:", round(float(below), 3))


if __name__ == "__main__":
    main()
