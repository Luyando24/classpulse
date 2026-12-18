import pandas as pd
from sklearn.metrics import recall_score


def group_report(test_df: pd.DataFrame, y_pred, group_col: str) -> pd.DataFrame:
    """test_df must contain at_risk (truth) and the grouping column."""
    rows = []
    for group, g in test_df.assign(pred=y_pred).groupby(group_col):
        negatives = g[g["at_risk"] == 0]
        rows.append(
            {
                group_col: group,
                "n": len(g),
                "recall": recall_score(g["at_risk"], g["pred"], zero_division=0),
                "false_positive_rate": float((negatives["pred"] == 1).mean()) if len(negatives) else None,
                "flag_rate": float((g["pred"] == 1).mean()),
            }
        )
    return pd.DataFrame(rows).round(3)
