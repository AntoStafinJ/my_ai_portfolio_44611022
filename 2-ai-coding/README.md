# 2. AI Coding — Bug Found & Fixed

This folder documents a real bug found in AI-generated code for `4-ai-mini-project/app.py`, how it was discovered, and the fix applied.

## 1. Code Written by AI (Initial Version)

The initial Groq API wrapper in `app.py` (`call_groq_json` and `generate_coach_feedback_and_plan`) used `max_tokens=1500`, did not pass `response_format={"type": "json_object"}` with fallback, and only asked for "valid JSON" without forbidding markdown fences or extra text:

```python
# Initial AI-generated call (buggy under reasoning-heavy prompts)
response = client.chat.completions.create(
    model="openai/gpt-oss-20b",
    messages=[
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ],
    temperature=0.2,
    max_tokens=1500,
)
content = response.choices[0].message.content or ""
return json.loads(content)
```

## 2. Bug Found

During multi-input testing in [4-ai-mini-project/test-log.md](../4-ai-mini-project/test-log.md):
- **Test 3** (Week `2026-10-05` + `"Include running and dumbbell rows"`) failed with `JSONDecodeError` because the model wrapped JSON in markdown fences or included extra text.
- **Test 4** (Week `2026-11-30` + empty note `""`) failed with `json_validate_failed` because `openai/gpt-oss-20b` spent tokens on internal reasoning and truncated the JSON response at `max_tokens=1500`.

## 3. How I Found It

I ran 10 systematic test cases against `data/workout_log.csv` (normal weeks, empty user notes, baseline weeks, and edge cases) and inspected the exceptions and raw API responses logged during Tests 3 and 4.

## 4. The Fix

In `4-ai-mini-project/app.py` (`call_groq_json`, `extract_json_payload`, and `generate_coach_feedback_and_plan`):
1. Increased `max_tokens` from `1500` to `4096` so reasoning tokens never truncate the JSON payload.
2. Added `response_format={"type": "json_object"}` with an automatic fallback if `json_validate_failed` occurs.
3. Tightened the Step 2 system prompt to require: `"Output strictly valid RFC-8259 JSON only (no markdown fences, no extra text, properly escaped quotes)"`.
4. Added `extract_json_payload()` to strip accidental markdown code fences before `json.loads()`.

```python
def call_groq_json(client: Groq, system_prompt: str, user_prompt: str) -> Dict[str, Any]:
    """Call Groq API using openai/gpt-oss-20b and return parsed JSON."""
    kwargs: Dict[str, Any] = {
        "model": MODEL_NAME,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.2,
        "max_tokens": 4096,
        "response_format": {"type": "json_object"},
    }
    try:
        response = client.chat.completions.create(**kwargs)
    except Exception as exc:
        if "json_validate_failed" in str(exc):
            kwargs.pop("response_format", None)
            response = client.chat.completions.create(**kwargs)
        else:
            raise
    content = response.choices[0].message.content or ""
    return extract_json_payload(content)
```

## 5. Verification After Fix

Re-running all 10 test cases in `4-ai-mini-project/test-log.md` resulted in **10/10 passing on the first attempt** with zero `JSONDecodeError` or truncation failures.
