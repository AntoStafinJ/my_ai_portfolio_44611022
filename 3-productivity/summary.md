# Productivity Sample 1 — AI-Made Project Summary

## AI-Generated Summary

**AI-33: Fitness Log Progress Coach** is a Streamlit web application that helps users track workout progression from CSV logs and plan safe weekly training. Instead of letting an LLM perform arithmetic directly, the app uses Python and Pandas to compute weekly rep volume (`sets * reps`), lifted tonnage (`sets * reps * weight_kg`), cardio minutes (`duration_min`), training consistency (`days_trained`), and all-time personal bests across 176 workout entries spanning 12 weeks and 11 exercises (`data/workout_log.csv`).

A two-step Groq workflow (`openai/gpt-oss-20b`) extracts user preferences from a plain-English check-in note and generates a motivating progress summary plus a structured JSON plan for next week. Finally, a Python validation gate (`validate_plan_and_volume`) rejects any hallucinated exercise names and enforces a strict 10% weekly rep-volume cap (`floor(last_week_rep_volume * 1.10)`).

## What I Verified

- **Dataset counts:** Checked `data/workout_log.csv` with Pandas and confirmed exact counts: `176` rows, `12` weeks (`2026-09-14` to `2026-12-05`), and `11` unique exercises.
- **Function & model names:** Verified `validate_plan_and_volume` and `openai/gpt-oss-20b` match `4-ai-mini-project/app.py`.
- **Math formula:** Confirmed `floor(last_week_rep_volume * 1.10)` matches the cap calculation in `app.py`.
