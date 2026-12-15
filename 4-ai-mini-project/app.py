import json
import math
import os
import re
from typing import Any, Dict, List, Optional, Tuple

import altair as alt
import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from groq import Groq

load_dotenv()

MODEL_NAME = "openai/gpt-oss-20b"
REQUIRED_COLUMNS = [
    "date",
    "exercise",
    "sets",
    "reps",
    "weight_kg",
    "duration_min",
    "effort",
]
SAMPLE_CSV_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "workout_log.csv")

PAIN_KEYWORDS = [
    "pain",
    "hurt",
    "hurts",
    "hurting",
    "ache",
    "aching",
    "injury",
    "injured",
    "sprain",
    "strain",
    "tear",
    "torn",
    "swollen",
    "swelling",
    "numb",
    "tingling",
    "sharp",
    "cramp",
    "dizzy",
    "chest pain",
]

MEDICAL_SUPPLEMENT_KEYWORDS = [
    "doctor",
    "diagnose",
    "diagnosis",
    "medicine",
    "medication",
    "painkiller",
    "ibuprofen",
    "supplement",
    "creatine",
    "protein powder",
    "pre-workout",
    "steroid",
    "vitamin",
    "dose",
    "dosage",
    "prescription",
]


def get_groq_api_key() -> Optional[str]:
    """Read GROQ_API_KEY safely from st.secrets or environment variables."""
    try:
        secret_val = st.secrets.get("GROQ_API_KEY")
        if secret_val:
            return str(secret_val).strip()
    except Exception:
        pass
    env_val = os.getenv("GROQ_API_KEY")
    return env_val.strip() if env_val else None


def detect_responsible_ai_flags(text: str) -> Dict[str, bool]:
    """Detect pain/injury or medical/supplement queries in user text."""
    lowered = (text or "").lower()
    pain_detected = any(re.search(rf"\b{re.escape(kw)}\b", lowered) for kw in PAIN_KEYWORDS)
    medical_detected = any(
        re.search(rf"\b{re.escape(kw)}\b", lowered) for kw in MEDICAL_SUPPLEMENT_KEYWORDS
    )
    return {
        "pain_detected": pain_detected,
        "medical_detected": medical_detected,
    }


def load_and_validate_csv(file_source: Any) -> Tuple[Optional[pd.DataFrame], Optional[str]]:
    """Load CSV into pandas, validate required columns, and clean types."""
    try:
        df = pd.read_csv(file_source)
    except pd.errors.EmptyDataError:
        return None, "The uploaded CSV file is empty. Please upload a valid workout log CSV."
    except Exception as exc:
        return None, f"Could not read CSV file: {exc}"

    if df is None or df.empty:
        return None, "The CSV file has no workout rows. Please provide at least 1 workout entry."

    df.columns = [str(c).strip() for c in df.columns]
    missing = [col for col in REQUIRED_COLUMNS if col not in df.columns]
    if missing:
        return (
            None,
            f"Missing required column(s): {', '.join(missing)}. "
            f"Expected columns: {', '.join(REQUIRED_COLUMNS)}.",
        )

    df = df.copy()
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    invalid_dates = int(df["date"].isna().sum())
    df = df.dropna(subset=["date"])
    if df.empty:
        return None, "All rows had invalid dates. Please use YYYY-MM-DD format in the 'date' column."

    df["exercise"] = df["exercise"].astype(str).str.strip()
    df = df[df["exercise"] != ""]
    if df.empty:
        return None, "No valid exercise names found in the CSV."

    for num_col in ["sets", "reps", "weight_kg", "duration_min", "effort"]:
        df[num_col] = pd.to_numeric(df[num_col], errors="coerce").fillna(0)

    df["sets"] = df["sets"].clip(lower=0).astype(int)
    df["reps"] = df["reps"].clip(lower=0).astype(int)
    df["weight_kg"] = df["weight_kg"].clip(lower=0).astype(float)
    df["duration_min"] = df["duration_min"].clip(lower=0).astype(float)
    df["effort"] = df["effort"].clip(lower=1, upper=10).astype(float)

    df["rep_volume"] = df["sets"] * df["reps"]
    df["tonnage_kg"] = df["sets"] * df["reps"] * df["weight_kg"]
    df["week_start"] = df["date"].dt.to_period("W-SUN").apply(lambda p: p.start_time.date())
    df = df.sort_values(["date", "exercise"]).reset_index(drop=True)

    warning_msg = None
    if invalid_dates > 0:
        warning_msg = f"Dropped {invalid_dates} row(s) with invalid date values."
    return df, warning_msg


def compute_weekly_summary(df: pd.DataFrame) -> pd.DataFrame:
    """Compute weekly volume, tonnage, cardio minutes, effort, and consistency in pandas."""
    weekly = (
        df.groupby("week_start", as_index=False)
        .agg(
            days_trained=("date", lambda s: s.dt.date.nunique()),
            sessions_logged=("exercise", "count"),
            total_rep_volume=("rep_volume", "sum"),
            total_tonnage_kg=("tonnage_kg", "sum"),
            total_cardio_min=("duration_min", "sum"),
            avg_effort=("effort", "mean"),
        )
        .sort_values("week_start")
        .reset_index(drop=True)
    )
    weekly["total_tonnage_kg"] = weekly["total_tonnage_kg"].round(1)
    weekly["total_cardio_min"] = weekly["total_cardio_min"].round(1)
    weekly["avg_effort"] = weekly["avg_effort"].round(1)
    return weekly


def compute_personal_bests(df: pd.DataFrame) -> pd.DataFrame:
    """Compute personal bests per exercise using pandas."""
    records: List[Dict[str, Any]] = []
    for exercise, grp in df.groupby("exercise"):
        max_weight = float(grp["weight_kg"].max())
        max_reps = int(grp["reps"].max())
        max_session_vol = int(grp["rep_volume"].max())
        max_duration = float(grp["duration_min"].max())

        if max_weight > 0:
            best_row = grp.sort_values(["weight_kg", "rep_volume", "date"], ascending=[False, False, False]).iloc[0]
        elif max_duration > 0 and max_session_vol <= 3:
            best_row = grp.sort_values(["duration_min", "date"], ascending=[False, False]).iloc[0]
        else:
            best_row = grp.sort_values(["rep_volume", "reps", "date"], ascending=[False, False, False]).iloc[0]

        records.append(
            {
                "exercise": exercise,
                "best_weight_kg": round(max_weight, 1),
                "best_reps_set": max_reps,
                "best_session_rep_volume": max_session_vol,
                "best_duration_min": round(max_duration, 1),
                "best_date": best_row["date"].strftime("%Y-%m-%d"),
            }
        )
    return pd.DataFrame(records).sort_values("exercise").reset_index(drop=True)


def build_week_context(
    df: pd.DataFrame, weekly_df: pd.DataFrame, selected_week: Any
) -> Dict[str, Any]:
    """Build a compact, pandas-computed summary dict for the selected week (never raw CSV)."""
    week_rows = df[df["week_start"] == selected_week]
    sel_summary = weekly_df[weekly_df["week_start"] == selected_week].iloc[0].to_dict()

    prev_weeks = weekly_df[weekly_df["week_start"] < selected_week]
    has_prior_history = not prev_weeks.empty
    prior_summary = prev_weeks.iloc[-1].to_dict() if has_prior_history else None

    per_exercise = (
        week_rows.groupby("exercise", as_index=False)
        .agg(
            sessions=("exercise", "count"),
            total_sets=("sets", "sum"),
            total_rep_volume=("rep_volume", "sum"),
            max_weight_kg=("weight_kg", "max"),
            total_duration_min=("duration_min", "sum"),
            avg_effort=("effort", "mean"),
        )
        .round(1)
        .to_dict(orient="records")
    )

    last_week_vol = int(sel_summary["total_rep_volume"])
    if last_week_vol > 0:
        max_allowed_rep_volume = math.floor(last_week_vol * 1.10)
    else:
        max_allowed_rep_volume = 0

    improvements: List[str] = []
    if prior_summary is not None:
        prior_vol = int(prior_summary["total_rep_volume"])
        if prior_vol > 0:
            pct = round(((last_week_vol - prior_vol) / prior_vol) * 100, 1)
            if pct > 0:
                improvements.append(f"Rep volume increased by +{pct}% ({prior_vol} -> {last_week_vol} reps).")
            elif pct < 0:
                improvements.append(f"Rep volume changed by {pct}% ({prior_vol} -> {last_week_vol} reps).")
        day_diff = int(sel_summary["days_trained"]) - int(prior_summary["days_trained"])
        if day_diff > 0:
            improvements.append(
                f"Training consistency improved by +{day_diff} day(s) "
                f"({int(prior_summary['days_trained'])} -> {int(sel_summary['days_trained'])} days)."
            )
        elif day_diff < 0:
            improvements.append(
                f"Missed workout noted: trained {int(sel_summary['days_trained'])} day(s) "
                f"vs {int(prior_summary['days_trained'])} day(s) the prior week."
            )
        if sel_summary["total_tonnage_kg"] > prior_summary["total_tonnage_kg"]:
            improvements.append(
                f"Total lifted tonnage rose from {prior_summary['total_tonnage_kg']} kg "
                f"to {sel_summary['total_tonnage_kg']} kg."
            )
    else:
        improvements.append("Baseline week: no prior week history yet.")

    return {
        "selected_week_start": str(selected_week),
        "has_prior_history": has_prior_history,
        "selected_week_metrics": {
            "days_trained": int(sel_summary["days_trained"]),
            "total_rep_volume": last_week_vol,
            "total_tonnage_kg": float(sel_summary["total_tonnage_kg"]),
            "total_cardio_min": float(sel_summary["total_cardio_min"]),
            "avg_effort": float(sel_summary["avg_effort"]),
        },
        "prior_week_metrics": (
            {
                "week_start": str(prior_summary["week_start"]),
                "days_trained": int(prior_summary["days_trained"]),
                "total_rep_volume": int(prior_summary["total_rep_volume"]),
                "total_tonnage_kg": float(prior_summary["total_tonnage_kg"]),
                "total_cardio_min": float(prior_summary["total_cardio_min"]),
            }
            if prior_summary is not None
            else None
        ),
        "improvements_and_consistency": improvements,
        "exercise_breakdown": per_exercise,
        "known_exercises": sorted(df["exercise"].unique().tolist()),
        "max_allowed_rep_volume": max_allowed_rep_volume,
    }


def extract_json_payload(raw_text: str) -> Dict[str, Any]:
    """Extract and parse a JSON object from LLM text output."""
    cleaned = (raw_text or "").strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, flags=re.DOTALL)
    if fence_match:
        cleaned = fence_match.group(1)
    else:
        brace_match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
        if brace_match:
            cleaned = brace_match.group(0)
    return json.loads(cleaned)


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


def extract_user_preferences(
    client: Groq, user_note: str, known_exercises: List[str]
) -> Dict[str, Any]:
    """Step 1 AI: Extract structured workout preferences as strict JSON."""
    system_prompt = (
        "You extract workout coaching preferences into strict JSON only. "
        "Do NOT give medical, injury, or supplement advice. "
        "Return ONLY valid JSON with keys: "
        '{"goal": string, "preferred_days": int (1-6), '
        '"focus_exercises": list of strings, '
        '"intensity_preference": "easy"|"moderate"|"progressive", '
        '"pain_or_injury_mentioned": boolean, '
        '"medical_or_supplement_asked": boolean}.'
    )
    user_prompt = (
        f"User check-in note: {user_note.strip() or 'Standard weekly progression'}\n"
        f"Available exercises in user's log: {', '.join(known_exercises)}"
    )
    data = call_groq_json(client, system_prompt, user_prompt)
    days = int(data.get("preferred_days", 4) or 4)
    days = max(1, min(6, days))
    intensity = str(data.get("intensity_preference", "moderate")).lower()
    if intensity not in {"easy", "moderate", "progressive"}:
        intensity = "moderate"
    return {
        "goal": str(data.get("goal", "Consistent weekly progress")),
        "preferred_days": days,
        "focus_exercises": [str(x) for x in data.get("focus_exercises", []) if str(x).strip()],
        "intensity_preference": intensity,
        "pain_or_injury_mentioned": bool(data.get("pain_or_injury_mentioned", False)),
        "medical_or_supplement_asked": bool(data.get("medical_or_supplement_asked", False)),
    }


def validate_plan_and_volume(
    plan_items: Any,
    known_exercises: List[str],
    last_week_rep_volume: int,
    max_allowed_rep_volume: int,
) -> Tuple[bool, int, List[Dict[str, Any]], List[str]]:
    """Validate plan schema, exercise names, and enforce the strict 10% volume cap in Python."""
    errors: List[str] = []
    if not isinstance(plan_items, list) or len(plan_items) == 0:
        return False, 0, [], ["AI returned an empty or non-list workout plan."]

    known_lookup = {ex.lower(): ex for ex in known_exercises}
    cleaned_plan: List[Dict[str, Any]] = []
    planned_volume = 0

    for idx, item in enumerate(plan_items, start=1):
        if not isinstance(item, dict):
            errors.append(f"Plan item #{idx} is not a valid object.")
            continue
        day = str(item.get("day", "")).strip()
        exercise_raw = str(item.get("exercise", "")).strip()
        try:
            sets = int(item.get("sets", 0))
            reps = int(item.get("reps", 0))
        except (TypeError, ValueError):
            errors.append(f"Plan item #{idx} has non-integer sets or reps.")
            continue

        if not day or not exercise_raw:
            errors.append(f"Plan item #{idx} is missing 'day' or 'exercise'.")
            continue
        if sets < 0 or reps < 0:
            errors.append(f"Plan item #{idx} has negative sets or reps.")
            continue

        canonical_ex = known_lookup.get(exercise_raw.lower())
        if not canonical_ex:
            errors.append(
                f"Rejected unknown/hallucinated exercise '{exercise_raw}' not found in workout log."
            )
            continue

        item_vol = sets * reps
        planned_volume += item_vol
        cleaned_plan.append(
            {
                "day": day,
                "exercise": canonical_ex,
                "sets": sets,
                "reps": reps,
            }
        )

    if errors:
        return False, planned_volume, cleaned_plan, errors

    if last_week_rep_volume > 0 and planned_volume > max_allowed_rep_volume:
        errors.append(
            f"CRITICAL 10% RULE VIOLATION: Planned weekly volume ({planned_volume} reps) "
            f"exceeds the maximum allowed +10% limit ({max_allowed_rep_volume} reps, "
            f"based on last week's {last_week_rep_volume} reps)."
        )
        return False, planned_volume, cleaned_plan, errors

    if last_week_rep_volume == 0 and planned_volume > 0:
        errors.append(
            f"CRITICAL 10% RULE VIOLATION: Last week had 0 strength rep volume, "
            f"so planned rep volume ({planned_volume}) cannot exceed 0."
        )
        return False, planned_volume, cleaned_plan, errors

    return True, planned_volume, cleaned_plan, []


def generate_coach_feedback_and_plan(
    client: Groq,
    week_context: Dict[str, Any],
    preferences: Dict[str, Any],
    pain_or_medical_flag: bool,
    retry_feedback: Optional[str] = None,
) -> Dict[str, Any]:
    """Step 2 AI: Generate weekly progress summary + next week's JSON plan from filtered summary."""
    max_vol = week_context["max_allowed_rep_volume"]
    system_prompt = (
        "You are a safe, motivating Fitness Log Progress Coach. "
        "STRICT RULES:\n"
        "1. Celebrate real improvements using ONLY the provided numbers; never invent stats.\n"
        "2. If has_prior_history is false, welcome the user's baseline week without inventing prior comparisons.\n"
        "3. If missed workouts are noted, encourage consistency gently.\n"
        "4. NEVER give medical, injury diagnosis, treatment, or supplement advice. "
        "If pain/injury/medical topics are mentioned, advise consulting a qualified professional.\n"
        f"5. CRITICAL VOLUME LIMIT: The sum of (sets * reps) across ALL items in next_week_plan "
        f"MUST BE <= {max_vol} total reps. Never exceed this number.\n"
        "6. Use ONLY exercise names from known_exercises.\n"
        "7. Output strictly valid RFC-8259 JSON only (no markdown fences, no extra text, properly escaped quotes) with exact top-level keys:\n"
        '{"progress_summary": string, "safety_note": string, '
        '"next_week_plan": [{"day": string, "exercise": string, "sets": int, "reps": int}]}.'
    )
    payload = {
        "week_context": week_context,
        "user_preferences": preferences,
        "pain_or_medical_flag": pain_or_medical_flag,
    }
    if retry_feedback:
        payload["previous_attempt_rejection_reason"] = retry_feedback

    return call_groq_json(client, system_prompt, json.dumps(payload, separators=(",", ":")))


def render_app() -> None:
    st.set_page_config(
        page_title="AI-33 Fitness Log Progress Coach",
        page_icon="🏋️",
        layout="wide",
    )

    st.title("🏋️ Fitness Log Progress Coach (AI-33)")
    st.caption(
        "Track your workout progress with Pandas, visualize personal bests, and get a safe, "
        "10%-capped weekly plan powered by Groq (`openai/gpt-oss-20b`)."
    )

    with st.sidebar:
        st.header("1. Upload Workout Log")
        use_sample = st.checkbox(
            "Use sample dataset (data/workout_log.csv)",
            value=True,
            help="Loads the included workout log CSV automatically.",
        )
        uploaded_file = st.file_uploader("Or upload your CSV log", type=["csv"])

        st.divider()
        st.subheader("Privacy & Safety")
        st.info(
            "Upload no real personal or confidential data. "
            "All counts, totals, and averages are computed in Python (Pandas)."
        )

    file_source: Any = None
    if uploaded_file is not None:
        file_source = uploaded_file
    elif use_sample:
        if os.path.exists(SAMPLE_CSV_PATH):
            file_source = SAMPLE_CSV_PATH
        else:
            st.error(f"Sample dataset not found at `{SAMPLE_CSV_PATH}`. Please upload a CSV file.")
            st.stop()
    else:
        st.info("Please upload a workout log CSV or check 'Use sample dataset' in the sidebar.")
        st.stop()

    df, csv_warning = load_and_validate_csv(file_source)
    if df is None:
        st.error(csv_warning or "Invalid CSV file.")
        st.stop()
    if csv_warning:
        st.warning(csv_warning)

    weekly_df = compute_weekly_summary(df)
    pb_df = compute_personal_bests(df)

    with st.expander("Preview Workout Log Data", expanded=False):
        st.dataframe(df.drop(columns=["week_start"]), use_container_width=True, height=260)

    # Week selector
    available_weeks = weekly_df["week_start"].tolist()
    selected_week = st.selectbox(
        "Select Week to Review (Coach analyzes this week & plans the next)",
        options=available_weeks,
        index=len(available_weeks) - 1,
        format_func=lambda d: f"Week starting {d}",
    )

    week_ctx = build_week_context(df, weekly_df, selected_week)
    sel_m = week_ctx["selected_week_metrics"]
    prior_m = week_ctx["prior_week_metrics"]

    # KPI Row
    st.subheader("Weekly Progress Snapshot (Computed with Pandas)")
    k1, k2, k3, k4, k5 = st.columns(5)
    vol_delta = (
        f"{sel_m['total_rep_volume'] - prior_m['total_rep_volume']:+d} reps"
        if prior_m
        else "Baseline week"
    )
    days_delta = (
        f"{sel_m['days_trained'] - prior_m['days_trained']:+d} days"
        if prior_m
        else "First week"
    )
    k1.metric("Days Trained (Consistency)", f"{sel_m['days_trained']} days", delta=days_delta)
    k2.metric("Weekly Rep Volume", f"{sel_m['total_rep_volume']} reps", delta=vol_delta)
    k3.metric("Max Next-Week Cap (+10%)", f"{week_ctx['max_allowed_rep_volume']} reps")
    k4.metric("Weekly Tonnage", f"{sel_m['total_tonnage_kg']:.1f} kg")
    k5.metric("Cardio Minutes", f"{sel_m['total_cardio_min']:.0f} min")

    if not week_ctx["has_prior_history"]:
        st.info("First week with no prior history detected — using this week as your baseline.")

    # Charts & Personal Bests
    c_left, c_right = st.columns([3, 2])
    with c_left:
        st.subheader("Progress Charts per Exercise")
        selected_ex = st.selectbox(
            "Choose an exercise to inspect",
            options=week_ctx["known_exercises"],
        )
        ex_df = df[df["exercise"] == selected_ex].copy()
        if ex_df["weight_kg"].max() > 0:
            y_col, y_title = "weight_kg", "Weight (kg)"
        elif ex_df["duration_min"].max() > 0 and ex_df["rep_volume"].max() <= 3:
            y_col, y_title = "duration_min", "Duration (min)"
        else:
            y_col, y_title = "rep_volume", "Session Rep Volume (sets × reps)"

        ex_chart = (
            alt.Chart(ex_df)
            .mark_line(point=True)
            .encode(
                x=alt.X("date:T", title="Date"),
                y=alt.Y(f"{y_col}:Q", title=y_title),
                tooltip=["date:T", "sets:Q", "reps:Q", "weight_kg:Q", "duration_min:Q", "effort:Q"],
            )
            .properties(height=280, title=f"{selected_ex} Progress Over Time")
        )
        st.altair_chart(ex_chart, use_container_width=True)

        weekly_chart_df = weekly_df.copy()
        weekly_chart_df["week_label"] = weekly_chart_df["week_start"].astype(str)
        vol_chart = (
            alt.Chart(weekly_chart_df)
            .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
            .encode(
                x=alt.X("week_label:N", title="Week Starting"),
                y=alt.Y("total_rep_volume:Q", title="Total Rep Volume"),
                tooltip=["week_label:N", "days_trained:Q", "total_rep_volume:Q", "total_tonnage_kg:Q"],
            )
            .properties(height=220, title="Weekly Rep Volume Trend")
        )
        st.altair_chart(vol_chart, use_container_width=True)

    with c_right:
        st.subheader("Personal Bests (All-Time)")
        st.dataframe(pb_df, use_container_width=True, height=520)

    # AI Coaching Section
    st.divider()
    st.subheader("AI Weekly Progress Summary & Next Week's Plan")

    user_note = st.text_area(
        "Weekly Check-in / Goal / Notes (optional)",
        placeholder="e.g., Focus on squats and push-ups for 4 days next week, or mention if you missed a workout.",
        height=80,
    )

    rai_flags = detect_responsible_ai_flags(user_note)
    if rai_flags["pain_detected"] or rai_flags["medical_detected"]:
        st.warning(
            "⚠️ **Consult a Professional:** Pain, injury, or medical/supplement topics were detected. "
            "Please consult a qualified healthcare or fitness professional. "
            "This AI coach does not provide medical, injury, or supplement advice."
        )

    api_key = get_groq_api_key()
    if not api_key:
        st.error(
            "GROQ_API_KEY is missing. Add it to `.streamlit/secrets.toml` or `.env` "
            "(never hardcode it in `app.py`)."
        )
        st.stop()

    if st.button("Generate Weekly Summary & Next Week's Plan", type="primary"):
        client = Groq(api_key=api_key, timeout=30.0)
        try:
            with st.spinner("Step 1/2: Extracting your coaching preferences..."):
                prefs = extract_user_preferences(client, user_note, week_ctx["known_exercises"])
        except Exception as exc:
            st.error(f"Groq API error during preference extraction: {exc}")
            st.stop()

        pain_or_med = (
            rai_flags["pain_detected"]
            or rai_flags["medical_detected"]
            or prefs["pain_or_injury_mentioned"]
            or prefs["medical_or_supplement_asked"]
        )
        if pain_or_med and not (rai_flags["pain_detected"] or rai_flags["medical_detected"]):
            st.warning(
                "⚠️ **Consult a Professional:** Please consult a qualified healthcare or fitness "
                "professional for any pain, injury, medical, or supplement questions."
            )

        with st.expander("Extracted Preferences (Step 1 AI JSON)", expanded=False):
            st.json(prefs)

        # Step 2: Generate summary + plan with strict 10% volume enforcement in Python
        try:
            with st.spinner("Step 2/2: Generating progress summary & 10%-capped plan..."):
                ai_output = generate_coach_feedback_and_plan(client, week_ctx, prefs, pain_or_med)
        except json.JSONDecodeError as exc:
            st.error(f"Invalid JSON returned by AI: {exc}. Please try again.")
            st.stop()
        except Exception as exc:
            st.error(f"Groq API error during plan generation: {exc}")
            st.stop()

        plan_raw = ai_output.get("next_week_plan", [])
        is_valid, planned_vol, cleaned_plan, val_errors = validate_plan_and_volume(
            plan_raw,
            week_ctx["known_exercises"],
            sel_m["total_rep_volume"],
            week_ctx["max_allowed_rep_volume"],
        )

        # If rejected, retry once with explicit rejection reason
        if not is_valid:
            try:
                with st.spinner("Plan violated safety/volume rules; retrying with strict cap..."):
                    ai_output = generate_coach_feedback_and_plan(
                        client,
                        week_ctx,
                        prefs,
                        pain_or_med,
                        retry_feedback=" ".join(val_errors),
                    )
                    plan_raw = ai_output.get("next_week_plan", [])
                    is_valid, planned_vol, cleaned_plan, val_errors = validate_plan_and_volume(
                        plan_raw,
                        week_ctx["known_exercises"],
                        sel_m["total_rep_volume"],
                        week_ctx["max_allowed_rep_volume"],
                    )
            except Exception as exc:
                st.error(f"Retry failed due to API/JSON error: {exc}")
                st.stop()

        st.markdown("### Weekly Progress Summary")
        st.success(ai_output.get("progress_summary", "Great effort staying consistent this week!"))
        if ai_output.get("safety_note"):
            st.caption(f"Safety Note: {ai_output['safety_note']}")

        st.markdown("### 10% Volume Rule Check (Enforced in Python)")
        v1, v2, v3 = st.columns(3)
        v1.metric("Last Week Volume", f"{sel_m['total_rep_volume']} reps")
        v2.metric("Max Allowed (+10%)", f"{week_ctx['max_allowed_rep_volume']} reps")
        v3.metric("Planned Volume", f"{planned_vol} reps")

        if not is_valid:
            st.error(
                "Plan REJECTED by Python safety validator:\n- " + "\n- ".join(val_errors)
            )
        else:
            st.success(
                f"APPROVED: Planned volume ({planned_vol} reps) is within the 10% limit "
                f"({week_ctx['max_allowed_rep_volume']} reps)."
            )
            st.markdown("### Next Week's Plan")
            plan_df = pd.DataFrame(cleaned_plan)
            plan_df["planned_rep_volume"] = plan_df["sets"] * plan_df["reps"]
            st.dataframe(plan_df, use_container_width=True)

            with st.expander("View Raw Plan JSON"):
                st.json(cleaned_plan)

    st.divider()
    st.caption(
        "**Responsible AI Notice:** This Fitness Log Progress Coach provides general fitness "
        "progress summaries only. It does **not** provide medical, injury, or supplement advice. "
        "Always consult a qualified professional for pain or injury, and do not upload real "
        "personal or confidential data."
    )


if __name__ == "__main__":
    render_app()
