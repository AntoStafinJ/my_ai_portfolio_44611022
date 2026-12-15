# Productivity Sample 3 — AI-Made Slide Outline

## AI-Generated 6-Slide Presentation Outline

1. **Slide 1: Problem Statement**
   - Turning raw CSV workout logs into weekly insights is tedious.
   - Asking an LLM directly causes math hallucinations, invented exercises, and unsafe volume spikes.
2. **Slide 2: Hybrid Architecture & Solution**
   - Python/Pandas computes 100% of metrics (volume, tonnage, cardio, personal bests).
   - Two-step Groq LLM (`openai/gpt-oss-20b`): Step 1 extracts preferences; Step 2 drafts summary + JSON plan.
3. **Slide 3: Live Working Demo**
   - Input: Week `2026-11-30` (483 reps, 531-rep cap) + `"Focus on squats and push-ups for 4 days next week"`.
   - Output: +36.4% progress summary + validated 525-rep 4-day plan (`https://miniproject44611022.streamlit.app/`).
4. **Slide 4: Testing & Failure Observations**
   - 10 test cases in `test-log.md` (normal flows, baseline week, bad CSV, 10% rule, Responsible AI).
   - Initial 8/10 pass: Tests 3 & 4 failed due to `JSONDecodeError` and `max_tokens=1500` truncation.
5. **Slide 5: Improvement & Re-test**
   - Fix: RFC-8259 JSON rule, `max_tokens=4096`, `response_format={"type": "json_object"}` with fallback.
   - Re-test result: 10/10 passing on the first attempt.
6. **Slide 6: Responsible AI & Takeaways**
   - No raw CSV rows sent to LLM; `GROQ_API_KEY` stored in `st.secrets`/`.env`.
   - Pain/medical/supplement keywords trigger a "consult a qualified professional" warning.

## What I Verified

- **Deliverables alignment:** Confirmed the slide sequence covers every required element in the Student Deliverables Guide (Problem, Solution, Working Demo, Testing, Improvement, Responsible AI).
- **Demo numbers:** Verified `483 reps`, `531` cap, `+36.4%`, and `525 reps` against Test 1 in `4-ai-mini-project/test-log.md`.
