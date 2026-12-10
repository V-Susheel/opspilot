"""Day 6: train the incident triage model (text -> category -> owning team) and record it in MLflow.

Run from the repo root (after ml/simulate.py):  python ml/train_triage.py
Exits with code 1 if the model is below the quality bars, which fails the pipeline job.
"""
import csv
import json
import os
import sys

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline

import tracking

DATA = tracking.ROOT / "data" / "tickets.csv"
REAL_CASES = tracking.ROOT / "eval" / "triage_cases.json"

# Quality bars. Raise them as the model improves; never lower them to let a worse model through.
MIN_TEST_MACRO_F1 = 0.85     # on held-out synthetic tickets
MIN_REAL_ACCURACY = 0.75     # on hand-written tickets the model never saw, phrased differently

PARAMS = {"ngram_max": 2, "C": 5.0, "test_size": 0.25, "seed": 42}


def build_model(params: dict) -> Pipeline:
    """TF-IDF turns text into word weights; logistic regression learns which words mean which team."""
    return Pipeline([
        ("tfidf", TfidfVectorizer(ngram_range=(1, params["ngram_max"]), sublinear_tf=True, lowercase=True)),
        ("clf", LogisticRegression(C=params["C"], max_iter=2000)),
    ])


def load_tickets() -> tuple[list[str], list[str]]:
    with DATA.open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    return [r["text"] for r in rows], [r["category"] for r in rows]


def train(texts: list[str], labels: list[str], params: dict = PARAMS) -> tuple[Pipeline, dict]:
    """Train on 75% of the tickets, score on the other 25% and on the hand-written cases."""
    x_train, x_test, y_train, y_test = train_test_split(
        texts, labels, test_size=params["test_size"], random_state=params["seed"], stratify=labels)
    model = build_model(params).fit(x_train, y_train)
    predicted = model.predict(x_test)

    real = json.loads(REAL_CASES.read_text(encoding="utf-8"))
    real_predicted = model.predict([c["text"] for c in real])

    metrics = {
        "test_accuracy": accuracy_score(y_test, predicted),
        "test_macro_f1": f1_score(y_test, predicted, average="macro"),
        "real_accuracy": accuracy_score([c["category"] for c in real], real_predicted),
        "train_size": len(x_train),
    }
    matrix = confusion_matrix(y_test, predicted, labels=model.classes_)
    misses = [f"{c['text']}  ->  predicted {p}, expected {c['category']}"
              for c, p in zip(real, real_predicted) if p != c["category"]]
    return model, {"metrics": metrics, "matrix": matrix, "misses": misses}


def main() -> int:
    texts, labels = load_tickets()
    model, result = train(texts, labels)
    metrics = result["metrics"]

    mlflow = tracking.start_mlflow("opspilot-triage")
    with mlflow.start_run() as run:
        mlflow.set_tag("git_sha", os.getenv("GITHUB_SHA", "local")[:7])
        mlflow.log_params(PARAMS)
        mlflow.log_metrics(metrics)
        header = "true \\ predicted," + ",".join(model.classes_)
        rows = [f"{name}," + ",".join(str(v) for v in row) for name, row in zip(model.classes_, result["matrix"])]
        mlflow.log_text("\n".join([header, *rows]), "confusion_matrix.csv")
        mlflow.log_text("\n".join(result["misses"]) or "none", "real_case_misses.txt")

        passed = tracking.gate("Triage model quality", [
            ("Test macro F1", metrics["test_macro_f1"], MIN_TEST_MACRO_F1),
            ("Hand-written accuracy", metrics["real_accuracy"], MIN_REAL_ACCURACY),
        ])
        mlflow.set_tag("gate", "passed" if passed else "failed")
        if result["misses"]:
            print("Hand-written tickets it got wrong:\n  " + "\n  ".join(result["misses"]))
        if not passed:
            return 1  # a failing model is recorded in MLflow, but never saved for the image

        path = tracking.save_bundle("triage", {"model": model, "version": run.info.run_id[:8], "metrics": metrics})
        mlflow.log_artifact(str(path))
        tracking.log_model_safely(mlflow, model, "model", "opspilot-triage")
        print(f"Saved {path.relative_to(tracking.ROOT)} (run {run.info.run_id[:8]})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
