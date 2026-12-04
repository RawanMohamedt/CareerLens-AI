"""Optional MLflow logging of one evaluation run. Free, local files only.

Used with `run_evaluation.py --mlflow`. Logs provider models, prompt versions,
weights, thresholds, git commit and every numeric metric. By default runs go to
a local SQLite file mlflow.db (git-ignored); set MLFLOW_TRACKING_URI to use a server.
MLflow is NOT in requirements.txt: the live app never imports it. Install it
only where you want the experiment table (`pip install mlflow`, or mlflow-skinny).

View the runs:  mlflow ui --backend-store-uri sqlite:///mlflow.db
"""
from __future__ import annotations

import os
from pathlib import Path

EXPERIMENT = "careerlens-evaluation"


def flatten_numbers(data, prefix: str = "") -> dict[str, float]:
    """Nested dict -> {"a.b": 1.0}, keeping only numbers (bool is not a metric)."""
    out: dict[str, float] = {}
    if isinstance(data, dict):
        for k, v in data.items():
            out.update(flatten_numbers(v, f"{prefix}{k}." if prefix or True else ""))
    elif isinstance(data, (int, float)) and not isinstance(data, bool):
        out[prefix.rstrip(".")] = float(data)
    return out


def flatten_params(data, prefix: str = "") -> dict[str, str]:
    out: dict[str, str] = {}
    if isinstance(data, dict):
        for k, v in data.items():
            out.update(flatten_params(v, f"{prefix}{k}."))
    elif data is not None:
        out[prefix.rstrip(".")] = str(data)[:250]
    return out


def split_run(run: dict) -> tuple[dict, dict]:
    """(params, metrics) from a run produced by build_run."""
    meta = run.get("meta", {})
    params = flatten_params({k: meta.get(k) for k in (
        "label", "mode", "git_commit", "dataset", "llm_models", "prompt_versions",
        "embedding_model", "weights", "thresholds")})
    metrics = flatten_numbers(run.get("metrics", {}))
    for k in ("cases_total", "cases_scored", "total_seconds"):
        if isinstance(meta.get(k), (int, float)):
            metrics[f"run.{k}"] = float(meta[k])
    return params, metrics


def log_run(run: dict, tracking_uri: str | None = None) -> str | None:
    """Log to MLflow. Returns the MLflow run id, or None when mlflow is not installed."""
    try:
        import mlflow
    except ImportError:
        print("mlflow is not installed, skipping tracking (pip install mlflow).")
        return None
    root = Path(__file__).resolve().parent.parent
    mlflow.set_tracking_uri(tracking_uri or os.getenv("MLFLOW_TRACKING_URI") or f"sqlite:///{root / 'mlflow.db'}")
    mlflow.set_experiment(EXPERIMENT)
    params, metrics = split_run(run)
    with mlflow.start_run(run_name=params.get("label", "run")) as active:
        mlflow.log_params(params)
        for name, value in metrics.items():
            mlflow.log_metric(name.replace(" ", "_"), value)
        return active.info.run_id
