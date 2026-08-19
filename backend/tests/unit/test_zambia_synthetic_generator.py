import csv
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
sys.path.insert(0, str(SCRIPTS))

from generate_zambia_synthetic import FIELDS, generate, write_csv
from audit_zambia_synthetic import audit


def test_generator_is_deterministic_and_schema_complete(tmp_path):
    first = generate(rows=500, fraud_rate=0.04, days=30, seed=260)
    second = generate(rows=500, fraud_rate=0.04, days=30, seed=260)

    assert first == second
    assert len(first) == 500
    assert list(first[0]) == FIELDS
    assert sum(row["isFraud"] for row in first) == 20
    assert all(row["currency"] == "ZMW" for row in first)
    assert all(row["synthetic"] == 1 for row in first)
    assert [row["timestamp"] for row in first] == sorted(row["timestamp"] for row in first)

    output = tmp_path / "sample.csv"
    write_csv(output, first)
    with output.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        assert reader.fieldnames == FIELDS
        assert len(list(reader)) == 500


def test_fraud_rows_have_scenario_and_technique():
    rows = generate(rows=1_000, fraud_rate=0.10, days=60, seed=42)
    fraud = [row for row in rows if row["isFraud"]]
    legitimate = [row for row in rows if not row["isFraud"]]

    assert len(fraud) == 100
    assert all(row["scenario"] != "legitimate" for row in fraud)
    assert all(row["technique_id"].startswith("FZ-T") for row in fraud)
    assert all(row["scenario"] == "legitimate" for row in legitimate)
    assert len({row["scenario"] for row in fraud}) >= 6
    assert sum(row["is_hard_negative"] for row in legitimate) / len(legitimate) >= 0.10
    assert sum(row["is_subtle_fraud"] for row in fraud) / len(fraud) >= 0.20


def test_strict_audit_passes(tmp_path):
    rows = generate(rows=5_000, fraud_rate=0.04, days=180, seed=260)
    output = tmp_path / "zambia.csv"
    write_csv(output, rows)
    report = audit(output)
    assert report["rows"] == 5_000
    assert report["hard_negative_rate"] >= 0.10
    assert report["subtle_fraud_rate"] >= 0.20
    assert len(report["scenario_counts"]) >= 8
