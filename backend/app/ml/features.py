import numpy as np
import pandas as pd

FEATURES = ["avg_pct", "last_pct", "min_pct", "std_pct", "slope", "attendance"]
KEYS = ["student_id", "term", "subject"]


def _slope(s: pd.Series) -> float:
    if len(s) < 3:
        return 0.0
    return float(np.polyfit(np.arange(len(s)), s.values, 1)[0])


def build_features(df: pd.DataFrame, checkpoint: int = 4, pass_mark: float = 50.0,
                   with_labels: bool = True) -> pd.DataFrame:
    """df: long format with student_id, term, subject, assess_idx, pct, attendance
    (and final_pct when with_labels is True)."""
    early = df[df["assess_idx"] < checkpoint].sort_values(KEYS + ["assess_idx"], kind="stable")
    g = early.groupby(KEYS)
    out = g["pct"].agg(avg_pct="mean", last_pct="last", min_pct="min",
                       std_pct="std").reset_index()
    out["std_pct"] = out["std_pct"].fillna(0.0)
    slopes = g["pct"].apply(_slope).rename("slope").reset_index()
    att = g["attendance"].first().reset_index()
    out = out.merge(slopes, on=KEYS).merge(att, on=KEYS)
    if with_labels:
        labels = df.drop_duplicates(KEYS)[KEYS + ["final_pct"]]
        out = out.merge(labels, on=KEYS)
        out["at_risk"] = (out["final_pct"] < pass_mark).astype(int)
    return out
