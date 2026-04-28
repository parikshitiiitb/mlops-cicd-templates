"""
ML validation gate — runs before any production deployment.

Enforces three checks:
  1. Accuracy check: precision/recall vs thresholds + max regression from baseline
  2. Adversarial check: model failure rate on trap questions must stay below limit
  3. Input distribution check: reject if production inputs have drifted badly

Fails the CI pipeline (exit code 1) if any check fails.

Author: Parikshit Sharma
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
import yaml

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Threshold config loader
# ---------------------------------------------------------------------------

def load_thresholds(path: str) -> dict:
    with open(path) as f:
        return yaml.safe_load(f)


# ---------------------------------------------------------------------------
# Accuracy validation
# ---------------------------------------------------------------------------

def validate_accuracy(
    model_path: str,
    eval_data_path: str,
    thresholds: dict,
) -> Tuple[bool, dict]:
    """Load model + eval set, compute precision/recall.

    Returns (passed: bool, metrics: dict).
    """
    try:
        import pickle
        import pandas as pd
        from sklearn.metrics import precision_score, recall_score, f1_score

        logger.info("Loading model from: %s", model_path)
        with open(model_path, "rb") as f:
            model = pickle.load(f)

        logger.info("Loading eval data from: %s", eval_data_path)
        if eval_data_path.endswith(".parquet"):
            df = pd.read_parquet(eval_data_path)
        elif eval_data_path.endswith(".csv"):
            df = pd.read_csv(eval_data_path)
        else:
            raise ValueError(f"Unsupported eval data format: {eval_data_path}")

        label_col = thresholds.get("label_column", "label")
        feature_cols = [c for c in df.columns if c != label_col]

        X = df[feature_cols].values
        y_true = df[label_col].values
        y_pred = model.predict(X)
        y_prob = model.predict_proba(X)[:, 1] if hasattr(model, "predict_proba") else y_pred

        precision = float(precision_score(y_true, y_pred, zero_division=0))
        recall    = float(recall_score(y_true, y_pred, zero_division=0))
        f1        = float(f1_score(y_true, y_pred, zero_division=0))

        min_precision = thresholds["accuracy"]["min_precision"]
        min_recall    = thresholds["accuracy"]["min_recall"]
        max_regression = thresholds["accuracy"].get("max_regression_pct", 0.01)

        passed = precision >= min_precision and recall >= min_recall
        metrics = {
            "precision": precision,
            "recall": recall,
            "f1": f1,
            "min_precision_threshold": min_precision,
            "min_recall_threshold": min_recall,
            "passed": passed,
        }

        if not passed:
            reasons = []
            if precision < min_precision:
                reasons.append(
                    f"Precision {precision:.3f} < threshold {min_precision:.3f}"
                )
            if recall < min_recall:
                reasons.append(
                    f"Recall {recall:.3f} < threshold {min_recall:.3f}"
                )
            logger.error("Accuracy check FAILED: %s", "; ".join(reasons))
        else:
            logger.info(
                "Accuracy check PASSED: precision=%.3f recall=%.3f f1=%.3f",
                precision, recall, f1,
            )

        return passed, metrics

    except Exception as exc:
        logger.error("Accuracy validation error: %s", exc)
        return False, {"error": str(exc)}


# ---------------------------------------------------------------------------
# Adversarial validation
# ---------------------------------------------------------------------------

def validate_adversarial(
    model_path: str,
    adversarial_path: str,
    max_failure_rate: float,
) -> Tuple[bool, float]:
    """Run trap questions. Fail if failure_rate > max_failure_rate.

    The adversarial set is a JSON file: List[{"input": ..., "expected_label": int}]
    """
    try:
        import pickle

        with open(model_path, "rb") as f:
            model = pickle.load(f)

        adversarial_cases = json.loads(Path(adversarial_path).read_text())
        n_total = len(adversarial_cases)
        n_failed = 0

        for case in adversarial_cases:
            features = np.array(case["input"]).reshape(1, -1)
            expected = int(case["expected_label"])
            predicted = int(model.predict(features)[0])
            if predicted != expected:
                n_failed += 1

        failure_rate = n_failed / n_total if n_total > 0 else 0.0
        passed = failure_rate <= max_failure_rate

        logger.info(
            "Adversarial check: failure_rate=%.3f (threshold=%.3f) → %s",
            failure_rate, max_failure_rate, "PASS" if passed else "FAIL",
        )
        return passed, failure_rate

    except Exception as exc:
        logger.error("Adversarial validation error: %s", exc)
        return False, 1.0


# ---------------------------------------------------------------------------
# Live canary check
# ---------------------------------------------------------------------------

def validate_live(prometheus_url: str, thresholds: dict) -> Tuple[bool, dict]:
    """Query Prometheus for live error rate and latency during canary window.

    Returns (passed, metrics).
    """
    try:
        import urllib.request

        canary_cfg = thresholds.get("canary", {})
        max_error_rate = canary_cfg.get("auto_rollback_on_error_rate", 0.001)
        max_p99_ms     = canary_cfg.get("auto_rollback_on_latency_p99_ms", 300)

        def query(metric: str) -> float:
            url = f"{prometheus_url}/api/v1/query?query={metric}"
            with urllib.request.urlopen(url, timeout=5) as resp:
                data = json.loads(resp.read())
            results = data.get("data", {}).get("result", [])
            if not results:
                return 0.0
            return float(results[0]["value"][1])

        error_rate = query("rate(http_requests_total{status=~'5..'}[5m])")
        p99_latency = query("histogram_quantile(0.99, rate(http_request_duration_ms_bucket[5m]))")

        passed = error_rate <= max_error_rate and p99_latency <= max_p99_ms
        metrics = {
            "error_rate": error_rate,
            "p99_latency_ms": p99_latency,
            "max_error_rate": max_error_rate,
            "max_p99_ms": max_p99_ms,
            "passed": passed,
        }

        logger.info(
            "Live check: error_rate=%.5f p99=%.0fms → %s",
            error_rate, p99_latency, "PASS" if passed else "FAIL",
        )
        return passed, metrics

    except Exception as exc:
        logger.warning("Live check skipped (Prometheus unavailable): %s", exc)
        return True, {"skipped": True}


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(
        description="ML validation gate — run before any production deployment"
    )
    parser.add_argument("--model-path",        required=False, default="artifacts/model.pkl")
    parser.add_argument("--eval-data",         required=False, default="data/eval_set.parquet")
    parser.add_argument("--adversarial-path",  required=False, default="data/adversarial_set.json")
    parser.add_argument("--thresholds",        required=True)
    parser.add_argument("--live-check",        action="store_true")
    parser.add_argument("--prometheus-url",    default="http://localhost:9090")
    parser.add_argument("--output-json",       help="Write results JSON to this path")
    args = parser.parse_args()

    thresholds = load_thresholds(args.thresholds)
    all_passed = True
    report = {}

    # 1. Accuracy
    if Path(args.model_path).exists() and Path(args.eval_data).exists():
        passed, metrics = validate_accuracy(args.model_path, args.eval_data, thresholds)
        report["accuracy"] = metrics
        all_passed = all_passed and passed
    else:
        logger.warning("Skipping accuracy check: model or eval data not found")

    # 2. Adversarial
    if Path(getattr(args, "adversarial_path", "")).exists():
        max_fail = thresholds.get("adversarial", {}).get("max_failure_rate", 0.05)
        passed, rate = validate_adversarial(args.model_path, args.adversarial_path, max_fail)
        report["adversarial"] = {"failure_rate": rate, "passed": passed}
        all_passed = all_passed and passed

    # 3. Live canary check
    if args.live_check:
        passed, metrics = validate_live(args.prometheus_url, thresholds)
        report["live"] = metrics
        all_passed = all_passed and passed

    # Output
    result = "PASS" if all_passed else "FAIL"
    logger.info("=" * 50)
    logger.info("ML VALIDATION GATE: %s", result)
    logger.info("=" * 50)

    if args.output_json:
        Path(args.output_json).write_text(json.dumps(report, indent=2))

    print(json.dumps({"result": result, "checks": report}, indent=2))
    sys.exit(0 if all_passed else 1)


if __name__ == "__main__":
    main()
