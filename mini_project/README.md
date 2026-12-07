# AI-33: Fitness Log Progress Coach

A full-stack Streamlit + Pandas + Groq AI application that tracks workout progress from a CSV training log, computes weekly volume, personal bests, and consistency in Python, and generates a motivating weekly progress summary plus a 10%-volume-capped plan for next week.

## Problem & Dataset Source

- **Problem:** Athletes and everyday lifters often struggle to turn raw workout logs into actionable, safe weekly progression without overtraining.
- **Dataset:** `data/workout_log.csv` (176 workout entries across 12 weeks and 11 exercises: `date`, `exercise`, `sets`, `reps`, `weight_kg`, `duration_min`, `effort`).

## AI Workflow

1. **CSV Upload & Validation (`st.file_uploader` + Pandas):** Validates required columns and data types; previews the log with `st.dataframe`.
2. **Pandas Analytics (100% Python, never LLM):** Computes weekly rep volume (`sets * reps`), lifted tonnage (`sets * reps * weight_kg`), cardio minutes, consistency (`days_trained`), and all-time personal bests per exercise.
3. **Step 1 AI (Preference Extraction):** Sends only the user's check-in note and known exercise list to Groq to extract structured JSON preferences and safety flags.
4. **Step 2 AI (Progress Summary & Next Week's Plan):** Sends only the Pandas-computed weekly summary (never the raw CSV) to Groq to generate a celebratory progress summary and a JSON plan (`day`, `exercise`, `sets`, `reps`).
5. **Python 10% Volume & Hallucination Gate:** Verifies every exercise exists in the log and enforces `sum(sets * reps) <= floor(last_week_rep_volume * 1.10)` in Python, rejecting any plan that exceeds the 10% cap.

All prompts are documented in [prompts/prompts.md](prompts/prompts.md).

## Model Used

- **`openai/gpt-oss-20b`** via the Groq API (`GROQ_API_KEY` loaded from `st.secrets` or `.env`, never hardcoded).

## Test Results Summary

- **10 / 10 test cases passed** (5 normal flows, first-week baseline with no prior history, missed-workout week, Python 10% rule rejection, invalid/empty CSV & hallucinated exercise rejection, and pain/supplement Responsible AI check).
- Full details are recorded in [test-log.md](test-log.md).

## Improvement & Re-test

- **Change made:** Tightened the Step 2 prompt to require strictly valid RFC-8259 JSON without markdown fences, increased `max_tokens` to `4096` for `openai/gpt-oss-20b`, and enabled `response_format={"type": "json_object"}` with fallback.
- **Result:** Eliminated `JSONDecodeError` and empty-generation errors observed during initial testing; all 10/10 cases passed on re-test without retries.

## Responsible AI Checks

- **No medical, injury, or supplement advice:** Both the system prompt and UI guardrails prohibit medical/supplement recommendations.
- **"Consult a professional" warning:** Automatically triggered in the UI whenever pain, injury, or medical/supplement keywords are detected.
- **Privacy:** Sidebar and footer remind users not to upload real personal or confidential data; API keys are kept out of source control via `.gitignore`.

## Run Locally

```bash
pip install -r requirements.txt
# Add your key to .streamlit/secrets.toml or .env
streamlit run app.py
```

## Live App Link

- *Pending deployment to Streamlit Community Cloud (add your `https://<your-app>.streamlit.app` link here after pushing to GitHub).*
