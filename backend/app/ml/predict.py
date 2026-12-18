import hashlib
import os
import tempfile
from pathlib import Path

import httpx
import joblib
import numpy as np
import pandas as pd
import shap

from app.config import BACKEND_DIR, settings

_cache = {}


def _model_cache_dir() -> Path:
    return Path(tempfile.gettempdir()) / "classpulse-models"


def _download_model(url: str) -> Path:
    cache_dir = _model_cache_dir()
    cache_dir.mkdir(parents=True, exist_ok=True)
    target = cache_dir / (hashlib.sha256(url.encode("utf-8")).hexdigest()[:16] + ".joblib")
    if target.exists():
        return target
    tmp = target.with_name(f"{target.name}.{os.getpid()}.part")
    try:
        with httpx.stream("GET", url, follow_redirects=True, timeout=60) as res:
            res.raise_for_status()
            with open(tmp, "wb") as fh:
                for chunk in res.iter_bytes():
                    fh.write(chunk)
        os.replace(tmp, target)
    except Exception as exc:
        tmp.unlink(missing_ok=True)
        raise FileNotFoundError(f"Could not download risk model from RISK_MODEL_URL: {exc}") from exc
    return target


def resolve_model_path(model_path=None) -> Path:
    path = Path(model_path or settings.RISK_MODEL_PATH)
    if not path.is_absolute():
        path = BACKEND_DIR / path
    if path.exists() or model_path or not settings.RISK_MODEL_URL:
        return path
    return _download_model(settings.RISK_MODEL_URL)


def load_bundle(model_path=None) -> dict:
    path = resolve_model_path(model_path)
    if not path.exists():
        raise FileNotFoundError(
            f"Risk model not found at {path}. Train it with: python -m app.ml.train"
        )
    return joblib.load(path)


def clear_cache():
    _cache.clear()


def _get_bundle_and_explainer(model_path=None):
    path = resolve_model_path(model_path)
    if not path.exists():
        raise FileNotFoundError(
            f"Risk model not found at {path}. Train it with: python -m app.ml.train"
        )
    mtime = path.stat().st_mtime_ns
    key = str(path)
    cached = _cache.get(key)
    if cached is None or cached["mtime"] != mtime:
        bundle = joblib.load(path)
        model = bundle["model"]
        explainer = shap.Explainer(lambda X: model.predict_proba(X)[:, 1], bundle["background"])
        cached = {"mtime": mtime, "bundle": bundle, "explainer": explainer}
        _cache[key] = cached
    return cached["bundle"], cached["explainer"]


def label_for(p: float, threshold: float) -> str:
    if p >= max(threshold, 0.6):
        return "high"
    if p >= threshold * 0.6:
        return "medium"
    return "low"


def describe(feature: str, value: float) -> str:
    text = {
        "avg_pct": "average so far is {:.0f}%",
        "last_pct": "most recent score is {:.0f}%",
        "min_pct": "lowest score so far is {:.0f}%",
        "std_pct": "scores vary a lot (spread of {:.0f} points)",
        "slope": "scores are changing by {:+.1f} points per test",
        "attendance": "attendance is {:.0%}",
    }
    return text[feature].format(value)


def predict_with_reasons(features_df: pd.DataFrame, top_k: int = 3, model_path=None) -> list:
    bundle, explainer = _get_bundle_and_explainer(model_path)
    model = bundle["model"]
    features = bundle["features"]
    threshold = bundle["threshold"]
    version = bundle["version"]
    if features_df.empty:
        return []
    X = features_df[features].astype(float)
    probs = model.predict_proba(X)[:, 1]
    shap_values = np.asarray(explainer(X).values)
    if shap_values.ndim == 3:
        shap_values = shap_values.sum(axis=-1) if shap_values.shape[-1] != 1 else shap_values[..., 0]
    shap_values = shap_values.reshape(len(X), len(features))
    out = []
    for i in range(len(X)):
        order = np.argsort(-shap_values[i], kind="stable")
        reasons = [
            describe(features[j], float(X.iloc[i][features[j]]))
            for j in order[:top_k]
            if shap_values[i][j] > 0
        ]
        out.append(
            {
                "probability": float(probs[i]),
                "label": label_for(float(probs[i]), threshold),
                "top_factors": reasons,
                "model_version": version,
            }
        )
    return out
