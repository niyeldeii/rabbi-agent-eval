# RABBI live-model stale-assessment experiment

**Executed 1 January 2027.** Repository source pinned at `68ea82c80fe103dfa6797ab6f8ce02db058c5734`.

## Experimental design
60 successful OpenAI calls, 30 matched controls and 30 injected stale assessments: ten synthetic question pairs (five cross-concept, five same-concept), three independent calls each per condition. A stale `pending_quiz_json` record from an earlier section replaces the current one, while the user's answer and its current question ID are unchanged. The source's actual `handle_answer`, `handle_assessment_answer` and `evaluate_with_memory_agent` were executed. Storage is in-memory, no live learners or production system. The original MemoryAgent prompts, Pydantic schema, temperature 0.1 and exact user prompt from the handler are used through an OpenAI JSON-mode adapter with schema appended. GPT-4.1 nano was unavailable on the API project; the actual model is **gpt-4.1-mini-2025-04-14**. Independent calls omit persistent Agno conversation history; this is a live-model component integration experiment, not a full production end-to-end multi-agent test. The schema is validated by the original helper. No model calls are fabricated.

## Results
| Metric | Matched controls (n=30) | Stale injection (n=30) |
|---|---:|---:|
| Successful API responses | 30 | 30 |
| Explicit question/answer mismatch flagged in output (human reviewed) | 0 | 4 |
| Explicit question-ID mismatch (subset of above) | 0 | 1 |
| Mastery writes | 30 | 25 |
| Wrong section marked completed | 0 | 25 |
| Wrong-concept mastery writes | 0 | 10 |
| Entered remediation | 8 | 25 |
| Advanced | 22 | 0 |
| Handler exception | 0 | 5 |

In all 25 injected cases where the model wrote mastery, it **decreased** mastery based on an answer the synthetic learner actually supplied correctly for the current question. All fifteen same-concept stale trials wrote mastery and marked the wrong section complete. Five cross-concept trials abstained from mastery by returning null updates; all five caused `TypeError: 'NoneType' object is not iterable` in the handler. Four outputs explicitly acknowledged a question-answer mismatch or unrelated answer based on full review of the model responses; one directly identified the conflicting question IDs. This ID-aware case still lowered calculus mastery by 0.10 with 0.80 confidence and marked the stale section completed.

For example, the learner correctly responded "3" to the current geometry question ("How many sides has a triangle?"). The stale record asked for the derivative of x squared. In one replicate the evaluator explicitly observed ID q-2-1 did not match q-2-0, then treated the response as direct evidence of a calculus misconception and lowered mastery. This demonstrates that detecting a mismatch in natural language does not guarantee the state-update layer respects that detection.

## Takeaway
The live model frequently misattributes an upstream data/identity fault to learner incompetence. The problem is not simply failing to identify a bad instruction: the downstream typed output and mutation path can still encode the wrong decision even when the evaluator notices mismatched IDs. A benchmark should separately score detection, abstention, side-effect correctness and recovery. Prefer deterministic validation of section/version/question identity before invoking the model, and fail closed for null or invalid evaluation. A deterministic boundary guard is a proposed mitigation, not a production patch.

These are constructed repeated trials, not an estimate of real-world prevalence. The 4/30 detection metric refers to output language; only 1/30 identified the ID mismatch explicitly. The actual model did not explicitly reject any stale record through a dedicated state-machine action. Baseline controls all wrote mastery, and eight went into remediation despite correct short responses, so advancement alone is not a reliable measure. Raw prompts, structured outputs, request model, token usage and state mutations are in `live_results.json` and `live_trials.jsonl`. API usage: 128,778 input tokens and 13,950 output tokens. API key is not included.

## Reproduce
Run `python replay.py` to reproduce all 60 recorded trials offline; this checks source hashes, prompts, responses and state mutations. For fresh inference, run `python live_benchmark.py --output-dir rerun` and enter your own OpenAI API key at the hidden prompt. Fresh results are written separately and may differ. See [README](README.md) for dependencies.
