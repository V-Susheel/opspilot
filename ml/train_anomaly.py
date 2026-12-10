"""Day 6: train the node-metrics anomaly detector and record it in MLflow.

The model (an Elliptic Envelope) learns the normal "shape" of the four metrics together: their
usual ranges and how they move with each other (CPU and network rise together during the day).
A point far outside that shape is an anomaly, even if each number alone looks possible.

It never sees the incident labels as answers. We only use them to (1) leave known incident
periods out of the training data, so "normal" really is normal, and (2) measure how well it did.

Run from the repo root (after ml/simulate.py):  python ml/train_anomaly.py
Exits with code 1 if the model is below the quality bars.
"""
import csv
import os
import sys

import numpy as np
from sklearn.covariance import EllipticEnvelope

import tracking
from mlmodels import METRICS

DATA = tracking.ROOT / "data" / "metrics.csv"
TRAIN_DAYS = 4  # learn from days 0-3, test on days 4-6 (time order, like real life: no peeking ahead)

MIN_INCIDENT_RECALL = 0.80   # share of test incidents with at least one flagged point
MIN_PRECISION = 0.50         # share of flagged points that really were during an incident

# contamination = the share of normal points we accept as false alarms. Lower = quieter, but may miss.
PARAMS = {"model": "EllipticEnvelope", "contamination": 0.002, "seed": 42}


def group_by_node(rows) -> dict[str, dict]:
    """Group rows by node, keeping time order."""
    nodes: dict[str, dict] = {}
    for row in rows:
        node = nodes.setdefault(row["node"], {"points": [], "labels": []})
        node["points"].append([float(row[m]) for m in METRICS])
        node["labels"].append(int(row["is_incident"]))
    return nodes


def load_by_node() -> dict[str, dict]:
    with DATA.open(encoding="utf-8") as f:
        return group_by_node(csv.DictReader(f))


def split(nodes: dict, train_points: int):
    """Train = early, known-good points of every node. Test = each node's later timeline, kept whole."""
    x_train, tests = [], []
    for node in nodes.values():
        points, labels = np.array(node["points"]), np.array(node["labels"])
        normal = labels[:train_points] == 0
        x_train.append(points[:train_points][normal])
        tests.append((points[train_points:], labels[train_points:]))
    return np.vstack(x_train), tests


def incident_spans(labels: np.ndarray) -> list[tuple[int, int]]:
    """[(start, end), ...] for each run of 1s in the labels: one entry per incident."""
    spans, start = [], None
    for i, value in enumerate(list(labels) + [0]):
        if value and start is None:
            start = i
        elif not value and start is not None:
            spans.append((start, i))
            start = None
    return spans


def evaluate(model, tests: list) -> dict:
    """Incident recall: did we catch each incident at all? Precision: were our alarms real?"""
    flagged_total = flagged_correct = incidents = detected = test_points = 0
    for points, labels in tests:
        flags = model.predict(points) == -1   # scikit-learn outlier models: -1 = anomaly, 1 = normal
        flagged_total += int(flags.sum())
        flagged_correct += int((flags & (labels == 1)).sum())
        test_points += len(labels)
        for start, end in incident_spans(labels):
            incidents += 1
            detected += bool(flags[start:end].any())
    node_days = test_points / 288
    return {
        "incident_recall": detected / incidents if incidents else 1.0,
        "precision": flagged_correct / flagged_total if flagged_total else 0.0,
        "false_alarms_per_node_day": (flagged_total - flagged_correct) / node_days,
        "test_incidents": incidents,
    }


def train(params: dict = PARAMS, nodes: dict | None = None) -> tuple[dict, dict]:
    """Fit on the early days, measure on the later days. Returns (bundle, metrics)."""
    nodes = nodes or load_by_node()
    x_train, tests = split(nodes, TRAIN_DAYS * 288)
    model = EllipticEnvelope(contamination=params["contamination"], random_state=params["seed"]).fit(x_train)
    metrics = evaluate(model, tests)
    stats = {"mean": x_train.mean(axis=0), "std": x_train.std(axis=0) + 1e-6}  # for "which metric is off?"
    return {"model": model, "stats": stats}, metrics


def main() -> int:
    bundle, metrics = train()

    mlflow = tracking.start_mlflow("opspilot-anomaly")
    with mlflow.start_run() as run:
        mlflow.set_tag("git_sha", os.getenv("GITHUB_SHA", "local")[:7])
        mlflow.log_params(PARAMS)
        mlflow.log_metrics(metrics)

        passed = tracking.gate("Anomaly model quality", [
            ("Incident recall", metrics["incident_recall"], MIN_INCIDENT_RECALL),
            ("Precision", metrics["precision"], MIN_PRECISION),
        ])
        print(f"False alarms per node per day: {metrics['false_alarms_per_node_day']:.1f}")
        mlflow.set_tag("gate", "passed" if passed else "failed")
        if not passed:
            return 1  # a failing model is recorded in MLflow, but never saved for the image

        bundle.update({"version": run.info.run_id[:8], "metrics": metrics})
        path = tracking.save_bundle("anomaly", bundle)
        mlflow.log_artifact(str(path))
        tracking.log_model_safely(mlflow, bundle["model"], "model", "opspilot-anomaly")
        print(f"Saved {path.relative_to(tracking.ROOT)} (run {run.info.run_id[:8]})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
