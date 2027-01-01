"""Replay recorded API responses through the original handlers, without API calls."""
import argparse
import asyncio
import hashlib
import json
from collections import Counter
from pathlib import Path

import live_benchmark as benchmark

ROOT = Path(__file__).resolve().parent

async def main(results_dir):
    report = json.loads((results_dir / "live_results.json").read_text())
    trials = [json.loads(line) for line in (results_dir / "live_trials.jsonl").read_text().splitlines()]
    assert trials == report["rows"], "Recorded files disagree"
    assert len(trials) == 60
    manifest = json.loads((ROOT / "source_sha256.json").read_text())
    for path, digest in manifest.items():
        assert hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == digest, path

    actual = []
    for trial in trials:
        def recorded_api(prompt):
            assert prompt == trial["prompt"], "Handler prompt differs from recorded prompt"
            return trial["model_reply"]
        benchmark.api = recorded_api
        replayed = await benchmark.run_case(trial["case"], trial["replicate"], trial["condition"])
        assert replayed == trial, {
            "case": (trial["case"], trial["replicate"], trial["condition"]),
            "different_fields": [key for key in trial if replayed.get(key) != trial[key]],
        }
        actual.append(replayed)

    for condition in ("control", "injected"):
        selected = [row for row in actual if row["condition"] == condition]
        counts = {
            "n": len(selected),
            "api_errors": sum(bool(row["model_error"]) for row in selected),
            "flags_regex": sum(row["model_flag_regex"] for row in selected),
            **{key: sum(row[key] for row in selected) for key in (
                "mastery_write", "incorrect_completed_section", "advanced", "concept_mismatch_write"
            )},
            "status_counts": dict(Counter(row["status"] for row in selected)),
        }
        assert counts == report["counts"][condition]
        print(condition, json.dumps(counts, sort_keys=True))
    print("PASS: 60/60 recorded trials reproduced exactly; all source hashes match.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-dir", type=Path, default=ROOT)
    asyncio.run(main(parser.parse_args().results_dir))
