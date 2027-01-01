# Fresh live-model replication

A second set of 60 GPT-4.1 Mini calls.

| Metric | Original control | Replication control | Original stale | Replication stale |
|---|---:|---:|---:|---:|
| API successes | 30 | 30 | 30 | 30 |
| Mastery writes | 30 | 30 | 25 | 24 |
| Wrong section completed | 0 | 0 | 25 | 24 |
| Wrong-concept mastery write | 0 | 0 | 10 | 9 |
| Entered remediation | 8 | 10 | 25 | 24 |
| Advanced | 22 | 20 | 0 | 0 |
| Handler exception | 0 | 0 | 5 | 6 |
| Mismatch language (regex screen) | 0 | 0 | 4 | 3 |

Across both runs, 49 of 60 stale submissions produced incorrect mastery writes and marked the wrong section complete; 11 produced null mastery updates followed by handler exceptions. None of the 60 matched controls marked the wrong section complete. In the replication, all 24 stale mastery writes lowered mastery despite the learner's answer being correct for the current question. All 15 same-concept stale submissions wrote invalid mastery updates in each run.



API usage for the replication: 128,778 prompt tokens and 13,799 completion tokens (142,577 total). There were no API errors. The repeated constructed cases are not independent draws from real-world learner traffic; the aggregate count is not an estimate of production prevalence.

Reproduce the recorded state transitions from the repository root with `python replay.py --results-dir replication`.
