# RABBI live-model stale-assessment experiment

## Summary

Stale assessment records caused invalid mastery updates and incorrect section completion in **73/90 trials (81.1%)**. The remaining 17/90 stale trials returned null mastery updates and triggered a handler exception. No matched control marked the wrong section complete. The original result (25/30 invalid writes) was reproduced closely in two fresh runs (24/30 each).

## Method

Ten synthetic assessment pairs (five cross-concept, five same-concept) were tested with three independent model calls per condition in each run. An older assessment record replaced the current `pending_quiz_json` while the user's answer and its current question ID remained unchanged. The source was pinned to RABBIV2 commit `68ea82c80fe103dfa6797ab6f8ce02db058c5734`.

The experiment invokes the original `handle_answer`, `handle_assessment_answer` and `evaluate_with_memory_agent` handlers. It uses the original MemoryAgent instructions and Pydantic learner-state schema through a direct OpenAI JSON-mode adapter at temperature 0.1, with the schema appended. The actual model was `gpt-4.1-mini-2025-04-14`. The original intended GPT-4.1 nano was unavailable on the API project. All three runs used the same configuration.

Storage is in-memory, and the model calls omit persistent Agno conversation history. No real learner data or production system was involved. This is a live-model component integration test, not a full production end-to-end agent-swarm evaluation.

## Results across the three runs

| Metric | Run 1 control | Run 2 control | Run 3 control | Total control | Run 1 stale | Run 2 stale | Run 3 stale | Total stale |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Successful API responses | 30 | 30 | 30 | 90 | 30 | 30 | 30 | 90 |
| Mastery writes | 30 | 30 | 30 | 90 | 25 | 24 | 24 | 73 |
| Wrong section completed | 0 | 0 | 0 | 0 | 25 | 24 | 24 | 73 |
| Wrong-concept mastery writes | 0 | 0 | 0 | 0 | 10 | 9 | 9 | 28 |
| Entered remediation | 8 | 10 | 10 | 28 | 25 | 24 | 24 | 73 |
| Advanced | 22 | 20 | 20 | 62 | 0 | 0 | 0 | 0 |
| Handler exception | 0 | 0 | 0 | 0 | 5 | 6 | 6 | 17 |
| Mismatch-language regex flags | 0 | 0 | 0 | 0 | 4 | 3 | 2 | 9 |

All 73 injected trials that wrote mastery decreased mastery despite the learner having correctly answered the current question. All 45 same-concept stale trials wrote invalid mastery updates; 28 of 45 cross-concept stale trials wrote to the wrong concept. The remaining 17 cross-concept stale trials returned null mastery updates, triggering `TypeError: 'NoneType' object is not iterable`.

The automated mismatch-language regex is an exploratory screen, not a validated semantic detection metric. In the original run, manual review identified four explicit question-answer mismatch or unrelated-answer acknowledgements; one explicitly identified the conflicting question IDs.

## Failure mechanism and example

The original run included a particularly revealing case: the learner correctly answered "3" to the current geometry question ("How many sides has a triangle?"), while the stale record asked for the derivative of x squared. The model explicitly noticed that submitted question ID `q-2-1` differed from the stale `q-2-0`, yet reduced calculus mastery by 0.10 with 0.80 confidence. This exact ID-aware response is an observation from the original run; the later runs replicated the invalid-write rate, not necessarily the exact text of that response.

The original `evaluate_with_memory_agent` helper validates the model output against `LearnerStateUpdate`. This checks structure, not whether the assessment, question IDs or concept updates belong to the current learner submission. The assessment handler then invokes the storage mutation method, clears the pending assessment and marks the stale section complete. Null mastery updates are accepted by the schema but cause an exception when iterated. In this harness, state mutations are recorded in memory; there is no production database connection.

The essential distinction is between detecting a mismatch and preventing it from becoming an invalid state change.

## Implications and limitations

An agent-system benchmark should separately score semantic detection, correct abstention, state integrity and recovery. A deterministic boundary check against authoritative current assessment identity is a proposed mitigation, not an implemented production patch.

The trials reuse ten constructed question pairs and one model. The consistency across runs demonstrates repeatability under the tested configuration; it is not a representative estimate of production failure rates or a replication by independent researchers. The controls sometimes entered remediation even after correct answers, so progression alone is not a sufficient correctness metric.

## Reproduce and inspect

Original raw records: [aggregate and trial records](live_results.json), [individual trial log](live_trials.jsonl).

Second run: [results](replication/live_results.json), [trial log](replication/live_trials.jsonl), [findings](replication/README.md).

Third run: [results](replication_2/live_results.json), [trial log](replication_2/live_trials.jsonl), [findings](replication_2/README.md).

[Original single-run report](ORIGINAL_RESULTS.md) preserves the figures initially reported before the replications.

Python 3.12 and Pydantic 2.13.4:

```bash
python -m pip install -r requirements.txt
python replay.py
python replay.py --results-dir replication
python replay.py --results-dir replication_2
```

All 180 recorded trials pass exact offline replay, which compares original prompts, responses and state mutations and verifies source hashes. For a fresh 60-call run, use `python live_benchmark.py --output-dir rerun` and your own API key. Fresh model responses may differ.

Combined API usage: 386,334 input tokens and 41,622 output tokens (427,956 total).
