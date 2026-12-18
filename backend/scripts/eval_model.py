"""Evaluate the at-risk model and fill Thesis Chapter 6 tables 6.1, 6.2 and 6.3 (SHAP).

Reproduces the training procedure from app.ml.train (time split on the latest term,
GroupKFold out-of-fold threshold selection for target recall) without overwriting the
deployed model artifact.

IMPORTANT: results computed on the synthetic bootstrap dataset are for pipeline
verification only. Replace --data with your real historical dataset before pasting
numbers into the thesis.
"""

import argparse
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import shap  # noqa: E402
from sklearn.model_selection import GroupKFold, cross_val_predict  # noqa: E402

from app.ml.fairness import group_report  # noqa: E402
from app.ml.features import FEATURES, build_features  # noqa: E402
from app.ml.train import TARGET_RECALL, _candidates, report, threshold_for_recall  # noqa: E402


def _markdown_table(frame: pd.DataFrame) -> str:
    cols = list(frame.columns)
    lines = [
        "| " + " | ".join(str(c) for c in cols) + " |",
        "| " + " | ".join(":----" for _ in cols) + " |",
    ]
    for _, row in frame.iterrows():
        cells = []
        for c in cols:
            v = row[c]
            if isinstance(v, (float, np.floating)):
                cells.append("" if pd.isna(v) else f"{v:.3f}")
            elif v is None or pd.isna(v):
                cells.append("")
            else:
                cells.append(str(v))
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def evaluate(data_path: str, checkpoint: int = 4, pass_mark: float = 50.0,
             target_recall: float = TARGET_RECALL, group_col: str = "subject") -> dict:
    df = pd.read_csv(data_path)
    data = build_features(df, checkpoint=checkpoint, pass_mark=pass_mark)
    terms = sorted(data["term"].unique())
    if len(terms) < 2:
        raise ValueError("Need at least two terms to split training and test data by time.")
    test_term = terms[-1]
    train = data[data["term"] < test_term].reset_index(drop=True)
    test = data[data["term"] == test_term].reset_index(drop=True)
    if train["at_risk"].nunique() < 2:
        raise ValueError("Training data must contain both at-risk and not-at-risk students.")

    group_values = None
    if group_col not in test.columns:
        if group_col not in df.columns:
            raise ValueError(f"Grouping column '{group_col}' not found in data or derived features.")
        group_values = df.drop_duplicates("student_id").set_index("student_id")[group_col]

    Xtr, ytr, gtr = train[FEATURES], train["at_risk"], train["student_id"]
    Xte, yte = test[FEATURES], test["at_risk"]

    results = []
    base_pred = (Xte["avg_pct"] < pass_mark).astype(int)
    base_row = report("baseline_rule", yte, base_pred, pass_mark - Xte["avg_pct"])
    base_row["threshold"] = np.nan
    results.append(base_row)

    n_splits = min(5, int(gtr.nunique()))
    if n_splits < 2:
        raise ValueError("Need at least two students for grouped cross-validation.")
    cv = GroupKFold(n_splits=n_splits)
    fitted = {}
    for name, model in _candidates().items():
        oof = cross_val_predict(model, Xtr, ytr, groups=gtr, cv=cv, method="predict_proba")[:, 1]
        threshold = threshold_for_recall(ytr, oof, target_recall)
        model.fit(Xtr, ytr)
        prob = model.predict_proba(Xte)[:, 1]
        pred = (prob >= threshold).astype(int)
        row = report(name, yte, pred, prob)
        row["threshold"] = round(threshold, 3)
        results.append(row)
        fitted[name] = {"model": model, "threshold": threshold, "pred": pred, "prob": prob}

    table = pd.DataFrame(results).round(3)
    display = table.rename(columns={
        "model": "Model", "accuracy": "Accuracy", "precision": "Precision (at-risk)",
        "recall": "Recall (at-risk)", "f1": "F1", "roc_auc": "ROC-AUC", "threshold": "Threshold",
    })
    best_name = max(fitted, key=lambda n: float(table.loc[table["model"] == n, "roc_auc"].iloc[0]))
    best = fitted[best_name]

    test_with_group = test.copy()
    if group_values is not None:
        test_with_group[group_col] = test_with_group["student_id"].map(group_values)
    fairness = group_report(test_with_group, best["pred"], group_col)
    fairness_display = fairness.rename(columns={
        group_col: "Group", "n": "n", "recall": "Recall",
        "false_positive_rate": "False-positive rate", "flag_rate": "Flag rate",
    })

    model = best["model"]
    background = Xtr.sample(min(100, len(Xtr)), random_state=1)
    explainer = shap.Explainer(lambda X: model.predict_proba(X)[:, 1], background)
    shap_values = np.asarray(explainer(Xte).values)
    if shap_values.ndim == 3:
        shap_values = shap_values.sum(axis=-1) if shap_values.shape[-1] != 1 else shap_values[..., 0]
    shap_values = shap_values.reshape(len(Xte), len(FEATURES))
    importance = (
        pd.DataFrame({"feature": FEATURES, "mean_abs_shap": np.abs(shap_values).mean(axis=0)})
        .sort_values("mean_abs_shap", ascending=False, kind="stable")
        .reset_index(drop=True)
        .round(4)
    )
    importance_display = importance.rename(
        columns={"feature": "Feature", "mean_abs_shap": "Mean abs SHAP (probability)"}
    )

    return {
        "table": table,
        "display": display,
        "best": best_name,
        "test_term": int(test_term),
        "train_rows": len(train),
        "test_rows": len(test),
        "fairness": fairness,
        "fairness_display": fairness_display,
        "group_col": group_col,
        "shap": importance,
        "shap_display": importance_display,
        "is_synthetic": "synthetic" in Path(data_path).name.lower(),
    }


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description="Model evaluation: Tables 6.1, 6.2 and SHAP feature importance.")
    parser.add_argument("--data", default=str(BACKEND_DIR / "data" / "synthetic_grades.csv"))
    parser.add_argument("--out-dir", default=str(BACKEND_DIR.parent / "evaluation" / "output"))
    parser.add_argument("--checkpoint", type=int, default=4)
    parser.add_argument("--pass-mark", type=float, default=50.0)
    parser.add_argument("--target-recall", type=float, default=TARGET_RECALL)
    parser.add_argument("--group-col", default="subject",
                        help="Column used for the fairness breakdown (e.g. subject, class, gender).")
    args = parser.parse_args(argv)

    out = evaluate(
        args.data,
        checkpoint=args.checkpoint,
        pass_mark=args.pass_mark,
        target_recall=args.target_recall,
        group_col=args.group_col,
    )
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out["table"].to_csv(out_dir / "model_comparison.csv", index=False)
    out["fairness"].to_csv(out_dir / "fairness_by_group.csv", index=False)
    out["shap"].to_csv(out_dir / "shap_global_importance.csv", index=False)

    caveat = (
        "> **SYNTHETIC BOOTSTRAP DATA** — these figures verify the evaluation pipeline only "
        "and must NOT be reported as real-world model performance. Re-run with --data pointing "
        "at the real historical dataset.\n"
        if out["is_synthetic"]
        else ""
    )
    report_md = "\n".join(
        [
            "# Model evaluation report",
            "",
            caveat,
            f"- Data: `{args.data}`",
            f"- Time split: train terms < {out['test_term']}, test term = {out['test_term']}",
            f"- Rows: train {out['train_rows']}, test {out['test_rows']}",
            f"- Target recall: {args.target_recall}",
            f"- Best model by ROC-AUC: **{out['best']}**",
            f"- Fairness grouping column: `{out['group_col']}`",
            "",
            "## Table 6.1 — Model comparison on the held-out test term",
            "",
            _markdown_table(out["display"]),
            "",
            "## Table 6.2 — Performance by group (best model)",
            "",
            _markdown_table(out["fairness_display"]),
            "",
            "## Table 6.3 (explanations) — Global feature importance (mean |SHAP|)",
            "",
            _markdown_table(out["shap_display"]),
            "",
        ]
    )
    (out_dir / "model_report.md").write_text(report_md, encoding="utf-8")
    print(report_md)
    print("Wrote:", out_dir / "model_comparison.csv", out_dir / "fairness_by_group.csv",
          out_dir / "shap_global_importance.csv", out_dir / "model_report.md")


if __name__ == "__main__":
    main()
