"""Validate a FraudSense model bundle before deployment.

Usage:
    python backend/scripts/validate_model_bundle.py --models-dir trained_models
"""
import argparse
import hashlib
import json
import math
import os
import sys
from pathlib import Path


REQUIRED_CANONICAL = (
    "fraud_classifier.pkl",
    "anomaly_detector.pkl",
    "anomaly_scaler.pkl",
    "behavioral_model.pkl",
    "fraud_graph.pkl",
    "feature_stats.json",
    "metrics.json",
)

OPTIONAL_PAIRS = (
    ("autoencoder.pkl", "autoencoder_scaler.pkl"),
    ("neural_network.keras", "neural_network_scaler.pkl"),
    ("neural_network_mlp.pkl", "neural_network_scaler.pkl"),
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def fail(errors: list[str], message: str) -> None:
    errors.append(message)
    print(f"ERROR: {message}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--models-dir", required=True)
    args = parser.parse_args()

    model_dir = Path(args.models_dir).expanduser().resolve()
    errors: list[str] = []
    print(f"Validating model bundle: {model_dir}")

    if not model_dir.is_dir():
        print(f"ERROR: directory does not exist: {model_dir}")
        return 1

    for name in REQUIRED_CANONICAL:
        if not (model_dir / name).is_file():
            fail(errors, f"missing required artifact: {name}")

    for model_name, companion_name in OPTIONAL_PAIRS:
        if (model_dir / model_name).exists() and not (model_dir / companion_name).exists():
            fail(errors, f"{model_name} exists without {companion_name}")

    if errors:
        return 1

    try:
        metrics = json.loads((model_dir / "metrics.json").read_text(encoding="utf-8"))
        stats = json.loads((model_dir / "feature_stats.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        fail(errors, f"invalid metadata JSON: {exc}")
        return 1

    manifest = metrics.get("manifest") or {}
    for key, name in manifest.items():
        if not isinstance(name, str) or not name or not (model_dir / name).is_file():
            fail(errors, f"manifest entry {key!r} points to an absent artifact: {name!r}")
    for key in ("fraud_classifier", "anomaly_detector", "behavioral_model"):
        name = manifest.get(key)
        if not name or not (model_dir / name).is_file():
            fail(errors, f"manifest entry {key!r} is missing or points to an absent file")

    contract = metrics.get("feature_contract") or {}
    expected_count = int(contract.get("feature_count", 19))
    feature_names = contract.get("feature_names") or []
    if feature_names and len(feature_names) != expected_count:
        fail(errors, "feature_contract count does not match feature_names")
    if not {"mean_amount", "std_amount"}.issubset(stats):
        fail(errors, "feature_stats.json lacks mean_amount/std_amount")

    checksums = metrics.get("checksums") or {}
    for name, expected in checksums.items():
        path = model_dir / name
        if not path.is_file():
            fail(errors, f"checksum references absent artifact: {name}")
        elif sha256(path) != expected:
            fail(errors, f"checksum mismatch: {name}")

    if metrics.get("synthetic_only") or metrics.get("training_mode") in {"synthetic_csv", "bootstrap_synthetic"}:
        if int(metrics.get("synthetic_samples", 0)) <= 0:
            fail(errors, "synthetic bundle reports no synthetic_samples")
        if int(metrics.get("real_samples", 0)) != 0:
            fail(errors, "synthetic-only bundle incorrectly reports real_samples")

    if errors:
        return 1

    os.environ["ML_MODELS_PATH"] = str(model_dir)
    backend_dir = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(backend_dir))

    try:
        from app.ml.feature_engineering import FEATURE_NAMES, extract_features
        from app.ml.fraud_classifier import fraud_classifier
        from app.ml.anomaly_detector import anomaly_detector
        from app.ml.behavioral_model import behavioral_model
        from app.ml.graph_analyzer import graph_analyzer

        if len(FEATURE_NAMES) != expected_count:
            fail(errors, f"runtime expects {len(FEATURE_NAMES)} features; bundle expects {expected_count}")

        loaded = {
            "fraud_classifier": fraud_classifier.load(str(model_dir / manifest["fraud_classifier"])),
            "anomaly_detector": anomaly_detector.load(str(model_dir / manifest["anomaly_detector"])),
            "behavioral_model": behavioral_model.load(str(model_dir / manifest["behavioral_model"])),
            "graph_analyzer": graph_analyzer.load(),
        }
        for name, ok in loaded.items():
            if not ok:
                fail(errors, f"could not load {name}")

        sample = {
            "amount": 125.50,
            "sender_account": "0970000001",
            "receiver_account": "0960000002",
            "timestamp": "2026-01-15T12:30:00",
            "merchant_category": "mobile_money_transfer",
            "payment_method": "mobile_money",
            "provider": "mtn",
            "is_vpn": False,
            "is_proxy": False,
        }
        features = extract_features(sample, stats)
        if len(features) != expected_count:
            fail(errors, f"smoke transaction produced {len(features)} features, expected {expected_count}")
        else:
            scores = {
                "classifier": fraud_classifier.predict(sample)[0],
                "anomaly": anomaly_detector.predict(features),
                "behavioral": behavioral_model.score(features),
            }
            for name, score in scores.items():
                if not math.isfinite(score) or not 0.0 <= score <= 1.0:
                    fail(errors, f"invalid {name} smoke score: {score}")
                else:
                    print(f"OK: {name} smoke score={score:.4f}")
    except Exception as exc:
        fail(errors, f"bundle load/smoke test failed: {type(exc).__name__}: {exc}")

    if errors:
        print(f"Validation failed with {len(errors)} error(s).")
        return 1

    print("Bundle validation passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
