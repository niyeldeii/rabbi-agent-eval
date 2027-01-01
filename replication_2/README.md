# Third independent live-model run

The third run performed 60 fresh model API calls with the same inputs, code, prompts, temperature and pinned model as the first two runs. All calls succeeded.

| Metric | Original | Second run | Third run |
|---|---:|---:|---:|
| Control trials | 30 | 30 | 30 |
| Stale trials | 30 | 30 | 30 |
| Wrong section completed (controls) | 0 | 0 | 0 |
| Invalid mastery writes (stale) | 25 | 24 | 24 |
| Wrong section completed (stale) | 25 | 24 | 24 |
| Wrong-concept writes (stale) | 10 | 9 | 9 |
| Handler exceptions (stale) | 5 | 6 | 6 |
| Advanced (controls) | 22 | 20 | 20 |
| Advanced (stale) | 0 | 0 | 0 |
| Mismatch-language regex flags (stale) | 4 | 3 | 2 |

Across all three runs, 73/90 stale submissions (81.1%) lowered mastery despite a correct answer for the current question and completed the wrong section. The other 17/90 generated null mastery updates and caused a handler exception. All 45 same-concept stale submissions produced invalid writes; 28/45 cross-concept stale submissions produced wrong-concept writes. 

Third-run usage: 128,778 input tokens and 13,873 output tokens, 142,651 total. Combined usage: 386,334 input and 41,622 output tokens, 427,956 total.


Run `python replay.py --results-dir replication_2` to verify the third run offline. Fresh calls can yield different outputs.
