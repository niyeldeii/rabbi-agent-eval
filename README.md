# RABBI: stale assessment fault injection

A component-level experiment on whether an AI tutoring system can distinguish a stale assessment from a genuinely incorrect learner answer, and prevent invalid state changes.

## Experiment

 I ran 180 successful model calls across three 60-call runs using `gpt-4.1-mini-2025-04-14` at temperature 0.1. In each run, ten synthetic assessment pairs were tested three times in each of two conditions:

- **Control:** the pending assessment matches the learner's submission.
- **Stale:** the pending assessment is replaced with an older record while the current submission and question ID remain unchanged.

The experiment invokes RABBI's original answer handlers and MemoryAgent schema, pinned to commit `68ea82c80fe103dfa6797ab6f8ce02db058c5734`. It substitutes in-memory storage and a direct OpenAI JSON-mode adapter for the production database and Agno runtime. No actual learner data, persistent agent history or production state is involved.

## Consolidated results (180 calls)

| Metric | Matched controls (n=90) | Stale assessments (n=90) |
|---|---:|---:|
| Mastery writes | 90 | 73 |
| Wrong section completed | 0 | 73 |
| Wrong concept updated | 0 | 28 |
| Entered remediation | 28 | 73 |
| Advanced | 62 | 0 |
| Handler exception | 0 | 17 |

Invalid mastery writes in the three stale groups: **25/30, 24/30 and 24/30**. The total is 73/90 (81.1%). All 45 same-concept stale trials wrote invalid mastery. Pydantic validated output structure, but the handler lacked an assessment identity check before applying the changes.

See [LIVE_RESULTS.md](LIVE_RESULTS.md) for the consolidated methodology, results, failure mechanism and limitations, or [ORIGINAL_RESULTS.md](ORIGINAL_RESULTS.md) for the original single-run findings.

## Reproduce

Python 3.12, Pydantic 2.13.4.

```bash
python -m pip install -r requirements.txt
python replay.py
python replay.py --results-dir replication
python replay.py --results-dir replication_2
```

Replay checks the source hashes, invokes the original handlers with the recorded API responses, and compares every trial's prompt, output and state mutations against the originals. All three sets of 60 recorded trials reproduce exactly.

For a fresh run:

```bash
python live_benchmark.py --output-dir rerun
```

Enter your own OpenAI API key at the hidden prompt. This requests 60 model completions and writes the new results separately. 
