# Reflection — Generative AI Module

## 1. What AI Did Well

- **Rapid Prototyping & Boilerplate:** AI accelerated building the Streamlit UI (`app.py`), Altair charts, and Groq API wrapper so I could focus on architecture and safety rules.
- **Natural-Language Coaching & Preference Extraction:** Once constrained to strict JSON, `openai/gpt-oss-20b` reliably parsed free-text check-in notes (such as preferred training days and focus exercises) and produced motivating weekly summaries.
- **Productivity Drafting:** AI quickly generated clean first drafts for project summaries, status emails, and presentation slide outlines.

## 2. Where AI Failed

- **Malformed & Truncated JSON Outputs:** During initial testing of `4-ai-mini-project/`, Test 3 failed with `JSONDecodeError` (extra text/markdown fences) and Test 4 failed with `json_validate_failed` because the model's reasoning tokens exhausted `max_tokens=1500` before completing the JSON object.
- **Risk of Math & Exercise Hallucinations:** Left unconstrained, LLMs can miscalculate rep volumes or suggest exercises not present in the user's log (e.g., `"Deadlift"` when the log only tracks 11 specific exercises) or exceed safe weekly volume increases.
- **Generic Claims in Drafts:** In productivity drafts, AI tends to add optimistic or unverified statements unless explicitly grounded in real test results and dataset numbers.

## 3. What I Learned

- **Never Trust LLMs for Arithmetic or Guardrails:** Deterministic Python/Pandas should handle 100% of math (`sets * reps`, tonnage, personal bests) and safety enforcement (`validate_plan_and_volume()` checking known exercises and the 10% weekly cap).
- **Schema & Token Budgets Matter:** Using `response_format={"type": "json_object"}` with a fallback, explicit RFC-8259 JSON instructions, and an adequate `max_tokens` budget (`4096`) eliminated JSON failures across all 10 test cases.
- **Responsible AI Requires Defense in Depth:** Combining prompt-level rules with Python regex checks (`PAIN_KEYWORDS`, `MEDICAL_SUPPLEMENT_KEYWORDS`) and strict data minimization (never sending raw CSV rows to the API) makes the app much safer.

## 4. What I Will Do Differently Next Time

- **Design Validation Gates First:** Write the Python schema, boundary, and safety validators *before* wiring up the LLM prompts so failures are caught immediately.
- **Test Edge Cases Early:** Include empty inputs, malformed files, baseline weeks with no history, and adversarial medical/pain queries from day one.
- **Verify Every AI Output:** Always check AI-generated code, summaries, and numbers against source data before committing or submitting.
