"""
Evaluate one or more FraudSense model bundles on a CSV/TSV dataset.

This script is designed for research-lab style shadow testing:
- compare multiple bundles on the same dataset
- evaluate with labels when available
- still produce useful risk/alert summaries when labels are absent

Usage examples:
  python backend/scripts/evaluate_model_bundle.py \
    --csv datasets/real_eval.csv \
    --models-dir trained_models \
    --models-dir trained_models_backup_20260821_151009

  python backend/scripts/evaluate_model_bundle.py \
    --csv datasets/real_eval.csv \
    --models-dir trained_models \
    --sample 5000 \
    --output-json /tmp/eval_report.json
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import subprocess
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Dict, Iterable, List, Tuple


DEFAULT_TRANSACTION = {
    "amount": 0.0,
    "currency": "ZMW",
    "sender_account": "",
    "receiver_account": "",
    "provider": "unknown",
    "payment_method": "mobile_money",
    "merchant_category": "mobile_money_transfer",
    "location_country": "ZM",
    "location_city": "",
    "is_vpn": False,
    "is_proxy": False,
    "device_fingerprint": None,
    "ip_address": None,
    "timestamp": None,
}

ALIASES = {
    "fraud": "is_fraud",
    "label": "is_fraud",
    "target": "is_fraud",
    "class": "is_fraud",
    "isfraud": "is_fraud",
    "sender": "sender_account",
    "sender_account_id": "sender_account",
    "nameorig": "sender_account",
    "user_id": "sender_account",
    "account_id": "sender_account",
    "receiver": "receiver_account",
    "recipient": "receiver_account",
    "namedest": "receiver_account",
    "from": "sender_account",
    "to": "receiver_account",
    "tx_type": "merchant_category",
    "transaction_type": "payment_method",
    "device_type": "provider",
    "merchant_country": "location_country",
}

KNOWN_FIELDS = {
    "amount",
    "currency",
    "sender_account",
    "receiver_account",
    "provider",
    "payment_method",
    "merchant_category",
    "location_country",
    "location_city",
    "is_vpn",
    "is_proxy",
    "device_fingerprint",
    "ip_address",
    "timestamp",
    "is_fraud",
}


def _normalize_header(name: str) -> str:
    return name.strip().lower().replace(" ", "_").replace("-", "_")


def _map_headers(headers: Iterable[str]) -> Dict[str, str]:
    mapping: Dict[str, str] = {}
    for header in headers:
        key = _normalize_header(header)
        mapped = ALIASES.get(key, key)
        mapping[header] = mapped if mapped in KNOWN_FIELDS else key
    return mapping


def _to_bool(value: Any) -> bool | None:
    if value is None:
        return None
    text = str(value).strip().lower()
    if text == "":
        return None
    if text in {"1", "true", "yes", "y", "fraud", "fraudulent"}:
        return True
    if text in {"0", "false", "no", "n", "legit", "legitimate"}:
        return False
    return None


def _to_float(value: Any) -> float | None:
    if value is None:
        return None
    text = str(value).strip().replace(",", "")
    if text == "":
        return None
    try:
        return float(text)
    except ValueError:
        return None


def _build_transaction(row: Dict[str, Any], mapping: Dict[str, str]) -> Tuple[Dict[str, Any], bool | None]:
    tx = dict(DEFAULT_TRANSACTION)
    label: bool | None = None

    for raw_key, raw_value in row.items():
        key = mapping.get(raw_key, raw_key)
        if key == "is_fraud":
            label = _to_bool(raw_value)
            continue
        if key not in tx:
            continue

        if key == "amount":
            tx[key] = _to_float(raw_value) or 0.0
        elif key in {"is_vpn", "is_proxy"}:
            tx[key] = bool(_to_bool(raw_value))
        else:
            tx[key] = raw_value.strip() if isinstance(raw_value, str) else raw_value

    return tx, label


def load_dataset(csv_path: Path, sample_limit: int | None = None) -> Tuple[List[Dict[str, Any]], List[bool | None], Dict[str, str]]:
    delimiter = "\t" if csv_path.suffix.lower() == ".tsv" else ","
    with csv_path.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle, delimiter=delimiter)
        headers = reader.fieldnames or []
        mapping = _map_headers(headers)
        transactions: List[Dict[str, Any]] = []
        labels: List[bool | None] = []
        for idx, row in enumerate(reader):
            if sample_limit is not None and idx >= sample_limit:
                break
            tx, label = _build_transaction(row, mapping)
            transactions.append(tx)
            labels.append(label)
    return transactions, labels, mapping


def _safe_rate(numerator: int, denominator: int) -> float:
    return float(numerator / denominator) if denominator else 0.0


def _risk_level(score: float, settings) -> str:
    if score >= settings.RISK_THRESHOLD_CRITICAL:
        return "critical"
    if score >= settings.RISK_THRESHOLD_HIGH:
        return "high"
    if score >= settings.RISK_THRESHOLD_MEDIUM:
        return "medium"
    return "low"


def _single_bundle_report(models_dir: Path, csv_path: Path, sample_limit: int | None, top_n: int) -> Dict[str, Any]:
    os.environ["ML_MODELS_PATH"] = str(models_dir.resolve())
    os.environ.setdefault("STRICT_FRAUD_SCORING", "0")
    os.environ.setdefault("ENVIRONMENT", "development")

    backend_dir = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(backend_dir))

    from app.config import settings
    from app.ml.feature_engineering import extract_features, load_feature_stats
    from app.ml.fraud_classifier import fraud_classifier
    from app.ml.anomaly_detector import anomaly_detector
    from app.ml.behavioral_model import behavioral_model
    from app.ml.graph_analyzer import graph_analyzer
    from app.ml.autoencoder_detector import autoencoder_detector
    from app.ml.advanced_graph_analyzer import advanced_graph_analyzer

    transactions, labels, mapping = load_dataset(csv_path, sample_limit=sample_limit)
    if not transactions:
        raise SystemExit("Dataset is empty after parsing")

    fraud_classifier.load(str(models_dir / "fraud_classifier.pkl"))
    anomaly_detector.load(str(models_dir / "anomaly_detector.pkl"))
    behavioral_model.load(str(models_dir / "behavioral_model.pkl"))
    graph_analyzer.load()
    autoencoder_detector.load()
    advanced_graph_analyzer.load()
    feature_stats = load_feature_stats(str(models_dir / "feature_stats.json"))

    scores: List[float] = []
    classifier_scores: List[float] = []
    risk_counts: Counter[str] = Counter()
    reason_counts: Counter[str] = Counter()
    provider_flag_counts: Counter[str] = Counter()
    merchant_flag_counts: Counter[str] = Counter()
    top_alerts: List[Dict[str, Any]] = []

    y_pred_high: List[int] = []
    y_pred_classifier: List[int] = []

    for idx, tx in enumerate(transactions):
        features = extract_features(tx, feature_stats)
        classifier_score, classifier_reasons = fraud_classifier.predict(tx)
        anomaly_score = anomaly_detector.predict(features)
        behavioral_score = behavioral_model.score(features)
        graph_score, graph_reasons = graph_analyzer.score_account(tx.get("sender_account", ""))
        autoencoder_score = autoencoder_detector.predict(features)
        advanced_graph_score, advanced_graph_reasons = advanced_graph_analyzer.score_account_advanced(
            tx.get("sender_account", "")
        )

        final_score = min(
            classifier_score * settings.SCORE_WEIGHT_CLASSIFIER
            + anomaly_score * settings.SCORE_WEIGHT_ANOMALY
            + behavioral_score * settings.SCORE_WEIGHT_BEHAVIORAL
            + graph_score * settings.SCORE_WEIGHT_GRAPH
            + autoencoder_score * settings.SCORE_WEIGHT_AUTOENCODER
            + advanced_graph_score * settings.SCORE_WEIGHT_ADVANCED_GRAPH,
            1.0,
        )
        risk_level = _risk_level(final_score, settings)

        reasons = []
        reasons.extend(classifier_reasons[:3])
        reasons.extend(graph_reasons[:2])
        reasons.extend(advanced_graph_reasons[:2])
        if anomaly_score >= 0.6:
            reasons.append(f"Anomaly detector elevated ({anomaly_score:.2f})")
        if behavioral_score >= 0.6:
            reasons.append(f"Behavioral model elevated ({behavioral_score:.2f})")
        if autoencoder_score >= 0.6:
            reasons.append(f"Autoencoder anomaly elevated ({autoencoder_score:.2f})")

        scores.append(final_score)
        classifier_scores.append(classifier_score)
        risk_counts[risk_level] += 1
        for reason in reasons:
            reason_counts[reason] += 1

        if risk_level in {"high", "critical"}:
            provider_flag_counts[str(tx.get("provider") or "unknown")] += 1
            merchant_flag_counts[str(tx.get("merchant_category") or "unknown")] += 1

        if labels[idx] is not None:
            y_pred_high.append(1 if final_score >= settings.RISK_THRESHOLD_HIGH else 0)
            threshold = getattr(fraud_classifier, "decision_threshold", 0.5)
            y_pred_classifier.append(1 if classifier_score >= threshold else 0)

        top_alerts.append({
            "row_index": idx,
            "score": round(final_score, 4),
            "classifier_score": round(classifier_score, 4),
            "risk_level": risk_level,
            "sender_account": tx.get("sender_account"),
            "receiver_account": tx.get("receiver_account"),
            "amount": tx.get("amount"),
            "provider": tx.get("provider"),
            "merchant_category": tx.get("merchant_category"),
            "label": labels[idx],
            "reasons": reasons[:5],
        })

        graph_analyzer.add_transaction(
            sender=str(tx.get("sender_account", "")),
            receiver=str(tx.get("receiver_account", "")),
            amount=float(tx.get("amount", 0) or 0.0),
            tx_id=f"eval_{idx}",
        )

    top_alerts = sorted(top_alerts, key=lambda item: item["score"], reverse=True)[:top_n]

    labeled_count = sum(1 for label in labels if label is not None)
    metrics: Dict[str, Any] = {}
    if labeled_count:
        from sklearn.metrics import accuracy_score, precision_recall_fscore_support, roc_auc_score

        true = [1 if label else 0 for label in labels if label is not None]

        high_precision, high_recall, high_f1, _ = precision_recall_fscore_support(
            true, y_pred_high, average="binary", zero_division=0
        )
        clf_precision, clf_recall, clf_f1, _ = precision_recall_fscore_support(
            true, y_pred_classifier, average="binary", zero_division=0
        )

        metrics = {
            "labeled_rows": labeled_count,
            "fraud_rate": _safe_rate(sum(true), len(true)),
            "shadow_high_risk": {
                "threshold": settings.RISK_THRESHOLD_HIGH,
                "accuracy": float(accuracy_score(true, y_pred_high)),
                "precision": float(high_precision),
                "recall": float(high_recall),
                "f1": float(high_f1),
                "alerts_per_1000": _safe_rate(sum(y_pred_high), len(y_pred_high)) * 1000.0,
                "auc": float(roc_auc_score(true, scores)) if len(set(true)) > 1 else None,
            },
            "classifier_threshold": {
                "threshold": float(getattr(fraud_classifier, "decision_threshold", 0.5)),
                "precision": float(clf_precision),
                "recall": float(clf_recall),
                "f1": float(clf_f1),
                "alerts_per_1000": _safe_rate(sum(y_pred_classifier), len(y_pred_classifier)) * 1000.0,
                "auc": float(roc_auc_score(true, classifier_scores)) if len(set(true)) > 1 else None,
            },
        }

    metrics_path = models_dir / "metrics.json"
    bundle_metrics = json.loads(metrics_path.read_text(encoding="utf-8")) if metrics_path.exists() else {}

    return {
        "bundle": {
            "path": str(models_dir.resolve()),
            "version_tag": bundle_metrics.get("version_tag"),
            "training_mode": bundle_metrics.get("training_mode"),
            "trained_on": bundle_metrics.get("trained_on"),
            "real_samples": bundle_metrics.get("real_samples"),
            "synthetic_samples": bundle_metrics.get("synthetic_samples"),
            "synthetic_only": bundle_metrics.get("synthetic_only"),
            "public_data_only": bundle_metrics.get("public_data_only"),
        },
        "dataset": {
            "path": str(csv_path.resolve()),
            "rows": len(transactions),
            "labeled_rows": labeled_count,
            "header_mapping": mapping,
        },
        "score_summary": {
            "mean_score": round(sum(scores) / len(scores), 4),
            "max_score": round(max(scores), 4),
            "min_score": round(min(scores), 4),
            "critical_rate": round(_safe_rate(risk_counts["critical"], len(scores)), 4),
            "high_rate": round(_safe_rate(risk_counts["high"], len(scores)), 4),
            "medium_rate": round(_safe_rate(risk_counts["medium"], len(scores)), 4),
            "low_rate": round(_safe_rate(risk_counts["low"], len(scores)), 4),
        },
        "evaluation_metrics": metrics,
        "top_reasons": [{"reason": reason, "count": count} for reason, count in reason_counts.most_common(12)],
        "flagged_breakdown": {
            "providers": [{"provider": key, "count": value} for key, value in provider_flag_counts.most_common(10)],
            "merchant_categories": [{"merchant_category": key, "count": value} for key, value in merchant_flag_counts.most_common(10)],
        },
        "top_alerts": top_alerts,
        "limitations": [
            "This script runs in shadow mode and does not simulate provider APIs, carrier USSD telemetry, or community-intel lookups.",
            "Velocity scoring is omitted in offline CSV evaluation because it depends on live Redis state.",
            "Graph-based scores become more informative as more rows from the same dataset are processed sequentially.",
        ],
    }


def _pick_python_interpreter() -> str:
    candidates = [
        os.environ.get("FRAUDSENSE_PYTHON"),
        str(Path(__file__).resolve().parents[1] / ".venv" / "bin" / "python"),
        str(Path(__file__).resolve().parents[2] / ".venv" / "bin" / "python"),
        sys.executable,
    ]
    for candidate in candidates:
        if candidate and Path(candidate).exists():
            return candidate
    return sys.executable


def _run_single_bundle_subprocess(models_dir: Path, csv_path: Path, sample_limit: int | None, top_n: int) -> Dict[str, Any]:
    python_bin = _pick_python_interpreter()
    cmd = [
        python_bin,
        str(Path(__file__).resolve()),
        "--csv", str(csv_path),
        "--models-dir", str(models_dir),
        "--top-n", str(top_n),
        "--_single_bundle_json",
    ]
    if sample_limit is not None:
        cmd.extend(["--sample", str(sample_limit)])
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        stderr = (result.stderr or "").strip()
        stdout = (result.stdout or "").strip()
        detail = stderr or stdout or f"exit code {result.returncode}"
        raise RuntimeError(
            f"bundle evaluation failed for {models_dir} using {python_bin}: {detail}"
        )
    return json.loads(result.stdout)


def _print_human_summary(report: Dict[str, Any]) -> None:
    dataset = report["dataset"]
    print(f"Dataset: {dataset['path']}")
    print(f"Rows: {dataset['rows']} | Labeled: {dataset['labeled_rows']}")
    print("")
    for bundle_report in report["bundle_reports"]:
        bundle = bundle_report["bundle"]
        summary = bundle_report["score_summary"]
        print(
            f"[{bundle['version_tag'] or 'unknown'}] "
            f"{bundle['training_mode'] or 'unknown'} | "
            f"mean={summary['mean_score']:.4f} high={summary['high_rate']:.2%} critical={summary['critical_rate']:.2%}"
        )
        metrics = bundle_report.get("evaluation_metrics") or {}
        if metrics:
            shadow = metrics.get("shadow_high_risk") or {}
            clf = metrics.get("classifier_threshold") or {}
            print(
                f"  shadow@{shadow.get('threshold')}: precision={shadow.get('precision', 0):.4f} "
                f"recall={shadow.get('recall', 0):.4f} f1={shadow.get('f1', 0):.4f} "
                f"alerts/1000={shadow.get('alerts_per_1000', 0):.1f}"
            )
            print(
                f"  classifier@{clf.get('threshold')}: precision={clf.get('precision', 0):.4f} "
                f"recall={clf.get('recall', 0):.4f} f1={clf.get('f1', 0):.4f}"
            )
        print("")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--csv", required=True)
    parser.add_argument("--models-dir", action="append", required=True)
    parser.add_argument("--sample", type=int, default=None)
    parser.add_argument("--top-n", type=int, default=20)
    parser.add_argument("--output-json", default=None)
    parser.add_argument("--stdout-json", action="store_true")
    parser.add_argument("--_single_bundle_json", action="store_true")
    args = parser.parse_args()

    csv_path = Path(args.csv).expanduser().resolve()
    if not csv_path.exists():
        raise SystemExit(f"Dataset not found: {csv_path}")

    model_dirs = [Path(item).expanduser().resolve() for item in args.models_dir]
    for model_dir in model_dirs:
        if not model_dir.exists():
            raise SystemExit(f"Model bundle not found: {model_dir}")

    if args._single_bundle_json:
        report = _single_bundle_report(model_dirs[0], csv_path, args.sample, args.top_n)
        sys.stdout.write(json.dumps(report, indent=2))
        return 0

    bundle_reports = [
        _run_single_bundle_subprocess(model_dir, csv_path, args.sample, args.top_n)
        for model_dir in model_dirs
    ]

    comparison = {
        "dataset": bundle_reports[0]["dataset"] if bundle_reports else {},
        "bundle_reports": bundle_reports,
    }

    if args.stdout_json:
        sys.stdout.write(json.dumps(comparison, indent=2))
        return 0

    _print_human_summary(comparison)
    if args.output_json:
        output_path = Path(args.output_json).expanduser().resolve()
        output_path.write_text(json.dumps(comparison, indent=2), encoding="utf-8")
        print(f"Saved JSON report to {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
