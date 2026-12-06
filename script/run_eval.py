"""
Evaluation runner for JobShield verification pipeline.

Runs the full end-to-end pipeline (`agent/pipeline.py:analyze_posting`) against
a labeled evaluation CSV (default: `tests/eval_real_world.csv`, 60 real-world US
and Indian postings — 30 fraudulent / 30 legitimate) and records precision,
recall, F1, accuracy, per-region metrics, and per-case audit records.

Threshold used: `risk_label in {"medium", "high"}` counts as "flagged as risky";
`"low"` counts as "not flagged."

Usage:
  python -m script.run_eval
  python -m script.run_eval --csv tests/eval_real_world.csv --out eval_results_real_world.json --workers 3
"""

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import csv
from datetime import datetime, timezone
import json
from typing import Any, Dict, List

from dotenv import load_dotenv

load_dotenv()

from agent.client import get_active_provider_summary  # noqa: E402
from agent.pipeline import analyze_posting  # noqa: E402

DEFAULT_EVAL_CSV_PATH = "tests/eval_real_world.csv"
DEFAULT_RESULTS_PATH = "eval_results_real_world.json"


def _compute_metrics(items: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Compute confusion counts and classification metrics for evaluated rows."""
    evaluated_items = [item for item in items if not item.get("error")]
    tp = fp = tn = fn = 0
    for item in evaluated_items:
        actual = bool(item["actual_fraud"])
        pred = bool(item["predicted_flagged"])
        if actual and pred:
            tp += 1
        elif not actual and pred:
            fp += 1
        elif not actual and not pred:
            tn += 1
        else:
            fn += 1

    evaluated = tp + fp + tn + fn
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
    accuracy = (tp + tn) / evaluated if evaluated else 0.0

    return {
        "n": len(items),
        "evaluated": evaluated,
        "error_count": len(items) - evaluated,
        "true_positives": tp,
        "false_positives": fp,
        "true_negatives": tn,
        "false_negatives": fn,
        "precision": round(precision, 3),
        "recall": round(recall, 3),
        "f1": round(f1, 3),
        "accuracy": round(accuracy, 3),
    }


def _evaluate_row(index: int, row: Dict[str, str]) -> tuple[int, Dict[str, Any]]:
    """Evaluate one CSV row end-to-end and return (index, audit_record)."""
    actual_fraud = str(row.get("fraudulent", "")).strip() == "1"
    source_id = row.get("source_id") or str(index + 1)
    region = (row.get("region") or "").strip() or None
    subcategory = (row.get("subcategory") or "").strip() or None
    text = row.get("text", "")

    try:
        result = analyze_posting(text)
        verdict = result["verdict"]
        predicted_flagged = verdict["risk_label"] in ("medium", "high")
        record: Dict[str, Any] = {
            "source_id": source_id,
            "region": region,
            "subcategory": subcategory,
            "actual_fraud": actual_fraud,
            "predicted_score": verdict["risk_score"],
            "predicted_label": verdict["risk_label"],
            "predicted_flagged": predicted_flagged,
            "correct": actual_fraud == predicted_flagged,
            "analysis_mode": result.get("analysis_mode", "full_llm"),
            "error": None,
        }
    except Exception as exc:
        record = {
            "source_id": source_id,
            "region": region,
            "subcategory": subcategory,
            "actual_fraud": actual_fraud,
            "predicted_score": None,
            "predicted_label": None,
            "predicted_flagged": None,
            "correct": False,
            "analysis_mode": "error",
            "error": str(exc),
        }
    return index, record


def run(eval_csv_path: str, results_path: str, workers: int = 3) -> Dict[str, Any]:
    """Run evaluation across all rows in `eval_csv_path` and save JSON report."""
    with open(eval_csv_path, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))

    ordered_results: List[Dict[str, Any]] = [{} for _ in range(len(rows))]
    max_workers = max(1, workers)

    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futures = {pool.submit(_evaluate_row, idx, row): idx for idx, row in enumerate(rows)}
        completed = 0
        for future in as_completed(futures):
            idx, record = future.result()
            ordered_results[idx] = record
            completed += 1
            status = (
                f"ERROR: {record['error']}"
                if record.get("error")
                else f"-> predicted={record['predicted_score']}/{record['predicted_label']}"
            )
            print(
                f"[{completed}/{len(rows)}] source_id={record['source_id']} "
                f"region={record.get('region') or '-'} actual_fraud={record['actual_fraud']} {status}",
                flush=True,
            )

    summary = _compute_metrics(ordered_results)

    by_region: Dict[str, Dict[str, Any]] = {}
    regions = sorted({r["region"] for r in ordered_results if r.get("region")})
    for reg in regions:
        by_region[reg] = _compute_metrics([r for r in ordered_results if r.get("region") == reg])

    provider_info = get_active_provider_summary()
    report = {
        "metadata": {
            "dataset": eval_csv_path,
            "threshold": "risk_label in {medium, high}",
            "provider": provider_info.get("provider"),
            "models": provider_info.get("models"),
            "workers": max_workers,
            "run_timestamp_utc": datetime.now(timezone.utc).isoformat(),
        },
        "summary": summary,
        "by_region": by_region,
        "results": ordered_results,
    }

    with open(results_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    print("\n" + "=" * 60)
    print(
        f"n={summary['n']}  evaluated={summary['evaluated']}  errors={summary['error_count']}  "
        f"TP={summary['true_positives']}  FP={summary['false_positives']}  "
        f"TN={summary['true_negatives']}  FN={summary['false_negatives']}"
    )
    print(
        f"Precision: {summary['precision']}  Recall: {summary['recall']}  "
        f"F1: {summary['f1']}  Accuracy: {summary['accuracy']}"
    )
    if by_region:
        print("By region:")
        for reg, stats in by_region.items():
            print(
                f"  {reg}: n={stats['n']} TP={stats['true_positives']} FP={stats['false_positives']} "
                f"TN={stats['true_negatives']} FN={stats['false_negatives']} "
                f"P={stats['precision']} R={stats['recall']} F1={stats['f1']} Acc={stats['accuracy']}"
            )
    print(f"Saved full results to {results_path}")
    return report


def main() -> None:
    """CLI entrypoint for JobShield evaluation."""
    parser = argparse.ArgumentParser(description="Run JobShield evaluation suite.")
    parser.add_argument("--csv", default=DEFAULT_EVAL_CSV_PATH, help="Path to evaluation CSV")
    parser.add_argument("--out", default=DEFAULT_RESULTS_PATH, help="Path to output JSON file")
    parser.add_argument("--workers", type=int, default=3, help="Concurrent worker count")
    args = parser.parse_args()
    run(args.csv, args.out, workers=args.workers)


if __name__ == "__main__":
    main()
