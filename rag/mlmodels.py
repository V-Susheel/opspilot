"""Day 6: the two ML models at run time. Training lives in ml/; this file only loads and predicts.

- Triage: incident text in, owning team and a confidence out.
- Anomaly: recent node metrics in, "is this unusual?" and the metric to blame out.

METRICS is shared with ml/train_anomaly.py, so training and serving use the same columns in the
same order (a mismatch between the two is a classic ML production bug).
"""
import os
import pathlib

import joblib
import numpy as np

METRICS = ["cpu_pct", "mem_pct", "disk_pct", "net_mbps"]  # column order the anomaly model expects

# Category -> owning team. The triage model predicts the category; people see the team.
TEAMS = {
    "compute": "Compute team",
    "kubernetes": "Platform (AKS) team",
    "networking": "Network team",
    "identity": "Identity and security team",
    "storage": "Storage team",
    "cicd": "Release engineering",
}

# When a metric looks wrong, this is the question OpsPilot's RAG is asked about it.
SUGGESTED_QUESTION = {
    "cpu_pct": "CPU on the VM is pinned above 90 percent",
    "mem_pct": "Server is running out of RAM and the app keeps getting slower",
    "disk_pct": "The VM disk is almost full",
    "net_mbps": "The node stopped sending network traffic and looks unreachable",
}

MIN_CONFIDENCE = 0.60  # below this, triage says "needs a human" instead of guessing
ALERT_POINTS = 3       # alert if any of the last 3 points (15 minutes) is an anomaly


def _model_dir() -> pathlib.Path:
    """Inside the container models sit next to the code; on a laptop they are in the repo root."""
    if os.getenv("MODEL_DIR"):
        return pathlib.Path(os.environ["MODEL_DIR"])
    here = pathlib.Path(__file__).resolve().parent
    return here / "models" if (here / "models").exists() else here.parent / "models"


def _load(name: str):
    path = _model_dir() / f"{name}.joblib"
    return joblib.load(path) if path.exists() else None


triage_bundle = _load("triage")
anomaly_bundle = _load("anomaly")


def status() -> dict:
    """Which models are loaded, and which training run produced them (shown on /health)."""
    return {
        "triage": triage_bundle["version"] if triage_bundle else "off",
        "anomaly": anomaly_bundle["version"] if anomaly_bundle else "off",
    }


def triage(text: str) -> dict:
    """Predict the category and owning team for an incident description."""
    model = triage_bundle["model"]
    probabilities = model.predict_proba([text])[0]
    best = int(np.argmax(probabilities))
    category, confidence = str(model.classes_[best]), float(probabilities[best])
    return {
        "category": category,
        "team": TEAMS.get(category, "Unknown"),
        "confidence": round(confidence, 3),
        "needs_human": confidence < MIN_CONFIDENCE,
    }


def detect(points: list[list[float]]) -> dict:
    """Score each point; alert on recent anomalies and say which metric is most out of line."""
    model, stats = anomaly_bundle["model"], anomaly_bundle["stats"]
    values = np.asarray(points, dtype=float)
    flags = model.predict(values) == -1      # scikit-learn outlier models: -1 means "anomaly"
    scores = -model.score_samples(values)    # higher = more unusual (distance from the normal shape)

    # Blame the metric furthest from its normal range in the last few points, in standard deviations.
    recent = values[-ALERT_POINTS:]
    z = np.abs((recent - stats["mean"]) / stats["std"]).max(axis=0)
    suspect = METRICS[int(np.argmax(z))]

    alert = bool(flags[-ALERT_POINTS:].any())
    return {
        "points": len(points),
        "anomalies": int(flags.sum()),
        "alert": alert,
        "latest_score": round(float(scores[-1]), 3),
        "suspect_metric": suspect if alert else None,
        "suggested_question": SUGGESTED_QUESTION[suspect] if alert else None,
    }
