import argparse
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import GroupKFold, cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from app.config import BACKEND_DIR, settings
from app.ml.features import FEATURES, build_features

TARGET_RECALL = 0.85


def report(name, y_true, y_pred, y_prob=None):
    row = {
        "model": name,
        "accuracy": accuracy_score(y_true, y_pred),
        "precision": precision_score(y_true, y_pred, zero_division=0),
        "recall": recall_score(y_true, y_pred, zero_division=0),
        "f1": f1_score(y_true, y_pred, zero_division=0),
    }
    row["roc_auc"] = roc_auc_score(y_true, y_prob) if y_prob is not None else np.nan
    return row


def _candidates():
    return {
        "logistic": make_pipeline(
            StandardScaler(),
            LogisticRegression(class_weight="balanced", max_iter=1000),
        ),
        "random_forest": RandomForestClassifier(
            n_estimators=300, min_samples_leaf=5, class_weight="balanced", random_state=42
        ),
        "grad_boost": GradientBoostingClassifier(random_state=42),
    }


def threshold_for_recall(y_true, oof_prob, target_recall=TARGET_RECALL):
    _, rec, thr = precision_recall_curve(y_true, oof_prob)
    ok = np.where(rec[:-1] >= target_recall)[0]
    return float(thr[ok[-1]]) if len(ok) else 0.5


def train_and_save(df: pd.DataFrame, output_path, checkpoint: int = 4, pass_mark: float = 50.0,
                   target_recall: float = TARGET_RECALL) -> dict:
    data = build_features(df, checkpoint=checkpoint, pass_mark=pass_mark)
    terms = sorted(data["term"].unique())
    if len(terms) < 2:
        raise ValueError("Need at least two terms to split training and test data by time.")
    test_term = terms[-1]
    train = data[data["term"] < test_term].reset_index(drop=True)
    test = data[data["term"] == test_term].reset_index(drop=True)
    Xtr, ytr, gtr = train[FEATURES], train["at_risk"], train["student_id"]
    Xte, yte = test[FEATURES], test["at_risk"]
    if ytr.nunique() < 2:
        raise ValueError("Training data must contain both at-risk and not-at-risk students.")

    results = []
    base_pred = (Xte["avg_pct"] < pass_mark).astype(int)
    results.append(report("baseline_rule", yte, base_pred, pass_mark - Xte["avg_pct"]))

    n_splits = min(5, int(gtr.nunique()))
    if n_splits < 2:
        raise ValueError("Need at least two students for grouped cross-validation.")
    cv = GroupKFold(n_splits=n_splits)
    best = None
    for name, model in _candidates().items():
        oof = cross_val_predict(model, Xtr, ytr, groups=gtr, cv=cv, method="predict_proba")[:, 1]
        threshold = threshold_for_recall(ytr, oof, target_recall)
        model.fit(Xtr, ytr)
        prob = model.predict_proba(Xte)[:, 1]
        pred = (prob >= threshold).astype(int)
        row = report(name, yte, pred, prob)
        row["threshold"] = round(threshold, 3)
        results.append(row)
        if best is None or row["roc_auc"] > best[1]["roc_auc"]:
            best = (name, row, model, threshold)

    results_df = pd.DataFrame(results).round(3)
    name, _, model, threshold = best
    bundle = {
        "model": model,
        "features": FEATURES,
        "threshold": threshold,
        "version": "risk-" + name + "-v1",
        "background": Xtr.sample(min(100, len(Xtr)), random_state=1),
        "metrics": results_df.to_dict(orient="records"),
        "pass_mark": pass_mark,
        "checkpoint": checkpoint,
        "test_term": int(test_term),
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, output)
    return {
        "results": results_df,
        "best": name,
        "threshold": threshold,
        "version": bundle["version"],
        "path": str(output),
        "train_rows": len(train),
        "test_rows": len(test),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description="Train and compare the at-risk prediction models.")
    parser.add_argument("--data", default=str(BACKEND_DIR / "data" / "synthetic_grades.csv"))
    parser.add_argument("--output", default=settings.RISK_MODEL_PATH)
    parser.add_argument("--checkpoint", type=int, default=4)
    parser.add_argument("--pass-mark", type=float, default=settings.PASS_MARK)
    parser.add_argument("--target-recall", type=float, default=TARGET_RECALL)
    args = parser.parse_args(argv)

    df = pd.read_csv(args.data)
    out = train_and_save(
        df,
        args.output,
        checkpoint=args.checkpoint,
        pass_mark=args.pass_mark,
        target_recall=args.target_recall,
    )
    print("Training rows:", out["train_rows"], " Test rows:", out["test_rows"])
    print(out["results"].to_string(index=False))
    print("Saved best model:", out["best"], "->", out["path"])


if __name__ == "__main__":
    main()
