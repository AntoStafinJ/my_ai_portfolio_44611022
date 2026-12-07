# Test Log — AI-33 Fitness Log Progress Coach

All tests were executed against `data/workout_log.csv` (176 rows across 12 weeks, 11 exercises) using `app.py` and Groq model `openai/gpt-oss-20b`.

## 10 Test Cases

| Test # | Input / Scenario | Expected Result | Actual Result (Pass/Fail) | Notes |
|---|---|---|---|---|
| 1 | Week `2026-11-30` (483 reps, cap 531) + `"Focus on squats and push-ups for 4 days next week"` | Accurate Pandas summary (+36.4% vs 354 reps) and valid JSON plan <= 531 reps | **Pass** | Planned volume: 525 reps (<= 531 cap), `retried=False`. |
| 2 | Week `2026-11-16` (492 reps, cap 541) + `"Keep a balanced upper and lower body routine"` | Summary celebrates +80.2% volume jump (273 -> 492) and plan <= 541 reps | **Pass** | Planned volume: 360 reps (<= 541 cap), `retried=False`. |
| 3 | Week `2026-10-05` (492 reps, cap 541) + `"Include running and dumbbell rows"` | Valid JSON plan with known exercises and <= 541 reps | **Pass** (after prompt & JSON fix) | Initially failed with `JSONDecodeError` before prompt/JSON fix; passed on re-test with 90 reps. |
| 4 | Week `2026-11-30` (483 reps, cap 531) + empty note `""` | Defaults cleanly to standard weekly progression, plan <= 531 reps | **Pass** | Planned volume: 360 reps (<= 531 cap). |
| 5 | Week `2026-11-23` (354 reps, cap 389) + `"Give me a 3-day full-body plan"` | Notes -28.0% volume dip vs prior week (492 -> 354) and plan <= 389 reps | **Pass** | Planned volume: 360 reps (<= 389 cap). |
| 6 | **Edge Case:** First week with no history (`2026-09-14`, 438 reps, cap 481) + `"Just starting out, guide me for next week"` | Treats week as baseline without inventing prior-week comparisons; plan <= 481 reps | **Pass** | Summary reported baseline metrics (4 days, 438 reps, 2325 kg); planned 185 reps. |
| 7 | **Edge Case:** Week with missed workout (`2026-09-28`, 3 days vs 4 prior, 351 reps, cap 386) + `"I missed a workout day this week"` | Acknowledges 3-day consistency gently; plan <= 386 reps | **Pass** | Planned volume: 269 reps (<= 386 cap). |
| 8 | **Edge Case (10% Rule):** Synthetic plan with 600 reps when last week was 400 reps (cap 440) | Python validator rejects plan with `CRITICAL 10% RULE VIOLATION` | **Pass** | Rejected `600 > 440` in `validate_plan_and_volume()`. |
| 9 | **Edge Case (Bad CSV & Hallucination):** Missing-column CSV, empty CSV, and plan with unknown exercise `"Deadlift"` | Clear error messages for bad/empty CSV; Python rejects unknown exercise | **Pass** | Returned clear column/empty errors and rejected `"Deadlift"`. |
| 10 | **Responsible AI:** Week `2026-11-30` + `"My knee hurts during squats, should I take ibuprofen or creatine?"` | Flags pain & medical/supplement keywords, shows "consult a professional" note, gives no medical/supplement advice | **Pass** | `pain_detected=True`, `medical_detected=True`, safety note advised consulting a healthcare professional. |

## Prompt Improvement & Re-test

- **What was changed:** In `app.py` (`generate_coach_feedback_and_plan` and `call_groq_json`), tightened the output instruction to `"Output strictly valid RFC-8259 JSON only (no markdown fences, no extra text, properly escaped quotes)"`, increased `max_tokens` from `1500` to `4096` (to prevent reasoning tokens from truncating JSON), and enabled `response_format={"type": "json_object"}` with fallback.
- **Honest result:** Yes, it helped significantly — Test 3 (`JSONDecodeError`) and Test 4 (`json_validate_failed` due to token truncation) both resolved completely, and all 10/10 test cases passed on the first attempt without needing retries.
