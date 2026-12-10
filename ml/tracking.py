"""Day 6: shared helpers for the training scripts. MLflow setup, the quality gate, the report.

Where runs are recorded depends on one environment variable, MLFLOW_TRACKING_URI:
  not set          -> a local file database, mlflow.db (view it with: mlflow ui --backend-store-uri sqlite:///mlflow.db)
  azureml://...    -> your Azure Machine Learning workspace (needs: pip install azureml-mlflow, az login)
The training code is identical either way; only the address changes.
"""
import os
import pathlib
import sys

import joblib

os.environ.setdefault("MLFLOW_DISABLE_TELEMETRY", "true")  # no usage stats sent to the MLflow project
os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")    # quieter logs

ROOT = pathlib.Path(__file__).resolve().parent.parent
MODELS = ROOT / "models"
sys.path.insert(0, str(ROOT / "rag"))  # lets the training scripts "import mlmodels", like the API does


def start_mlflow(experiment: str):
    """Point MLflow at the right place and pick the experiment (a folder of runs)."""
    import mlflow  # imported here so unit tests can run without MLflow installed

    mlflow.set_tracking_uri(os.getenv("MLFLOW_TRACKING_URI") or f"sqlite:///{ROOT / 'mlflow.db'}")
    mlflow.set_experiment(experiment)
    return mlflow


def save_bundle(name: str, bundle: dict) -> pathlib.Path:
    """Save the model + its metadata as one file. The Docker image copies models/ in."""
    MODELS.mkdir(exist_ok=True)
    path = MODELS / f"{name}.joblib"
    joblib.dump(bundle, path)
    return path


def gate(title: str, results: list[tuple[str, float, float]]) -> bool:
    """Compare each metric with its minimum, print a markdown table, and return True if all pass.

    In GitHub Actions the table is also written to the job summary page.
    """
    passed = all(value >= minimum for _, value, minimum in results)
    lines = [f"## {title}: {'PASSED' if passed else 'FAILED'}", "", "| Metric | Result | Minimum |",
             "| --- | --- | --- |"]
    lines += [f"| {name} | {value:.2f} | {minimum:.2f} |" for name, value, minimum in results]
    report = "\n".join(lines)
    print("\n" + report + "\n")
    summary = os.getenv("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as f:
            f.write(report + "\n\n")
    return passed


def log_model_safely(mlflow, model, name: str, registered_name: str) -> None:
    """Log the model to MLflow and register a new version. A registry hiccup must not lose the run."""
    try:
        mlflow.sklearn.log_model(sk_model=model, name=name, registered_model_name=registered_name)
    except Exception as error:  # tracking is best effort; the model file is already saved
        print(f"WARNING: model was trained and saved, but MLflow could not log/register it: {error}")
