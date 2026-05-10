
import streamlit as st
import pandas as pd
from datetime import time
import plotly.express as px

from file_parser import load_and_validate_file
from scheduler import generate_training_schedule

st.set_page_config(
    page_title="Training Scheduler",
    page_icon="📅",
    layout="wide"
)

st.title("📅 Training Scheduler Dashboard")
st.markdown("Upload an Excel file and generate optimized training schedules.")

# =========================
# Sidebar Settings
# =========================

st.sidebar.header("⚙️ Scheduling Settings")

training_window_start = st.sidebar.time_input(
    "Training Window Start",
    value=time(13, 0)
)

training_window_end = st.sidebar.time_input(
    "Training Window End",
    value=time(17, 0)
)

base_duration = st.sidebar.number_input(
    "Base Training Duration (minutes)",
    min_value=5,
    max_value=480,
    value=30,
    step=5
)

concurrent_limit = st.sidebar.number_input(
    "Max Concurrent Agents per MU_Name + c_date",
    min_value=1,
    max_value=50,
    value=2,
    step=1
)

skill_multiplier = st.sidebar.checkbox(
    "Enable Skill-Based Duration Scaling",
    value=True
)

allow_outside_window = st.sidebar.checkbox(
    "Allow fallback scheduling outside training window",
    value=True
)

slot_interval = st.sidebar.number_input(
    "Slot Search Interval (minutes)",
    min_value=5,
    max_value=60,
    value=15,
    step=5
)

st.sidebar.subheader("⛔ Excluded Time Range")

exclude_start = st.sidebar.time_input(
    "Exclude Start Time",
    value=time(15, 0)
)

exclude_end = st.sidebar.time_input(
    "Exclude End Time",
    value=time(16, 0)
)

excluded_ranges = [
    (exclude_start, exclude_end)
]

uploaded_file = st.file_uploader(
    "📂 Upload Excel File",
    type=["xlsx"]
)

# =========================
# Main Logic
# =========================

if uploaded_file:

    try:
        df = load_and_validate_file(uploaded_file)

        st.success("✅ File uploaded successfully")

        with st.expander("Preview Uploaded Data"):
            st.dataframe(df.head(20), use_container_width=True)

        if st.button("🚀 Generate Schedule"):

            progress = st.progress(0)

            with st.spinner("Generating optimized schedule..."):

                scheduled_df, unscheduled_df, stats = generate_training_schedule(
                    df=df,
                    training_window_start=training_window_start,
                    training_window_end=training_window_end,
                    base_duration=base_duration,
                    concurrent_limit=concurrent_limit,
                    skill_multiplier=skill_multiplier,
                    slot_interval=slot_interval,
                    allow_outside_window=allow_outside_window,
                    excluded_ranges=excluded_ranges,
                    progress_bar=progress
                )

            st.success("Scheduling completed")

            # =========================
            # Metrics
            # =========================

            col1, col2, col3 = st.columns(3)

            col1.metric("Scheduled", stats['scheduled'])
            col2.metric("Unscheduled", stats['unscheduled'])
            col3.metric("Total", stats['total'])

            # =========================
            # Filters
            # =========================

            st.subheader("📋 Final Schedule")

            col1, col2 = st.columns(2)

            if not scheduled_df.empty and 'c_date' in scheduled_df.columns:
                available_dates = sorted(
                    scheduled_df['c_date'].astype(str).unique().tolist()
                )
            else:
                available_dates = []

            if not scheduled_df.empty and 'MU_Name' in scheduled_df.columns:
                available_mu = sorted(
                    scheduled_df['MU_Name'].astype(str).unique().tolist()
                )
            else:
                available_mu = []

            selected_dates = col1.multiselect(
                "Filter by c_date",
                available_dates,
                default=available_dates
            )

            selected_mu = col2.multiselect(
                "Filter by MU_Name",
                available_mu,
                default=available_mu
            )

            filtered_df = scheduled_df[
                scheduled_df['c_date'].astype(str).isin(selected_dates)
            ]

            filtered_df = filtered_df[
                filtered_df['MU_Name'].astype(str).isin(selected_mu)
            ]

            st.dataframe(filtered_df, use_container_width=True)

            # =========================
            # Timeline Visualization
            # =========================

            if not filtered_df.empty:

                chart_df = filtered_df.copy()

                chart_df['TrainingStart'] = pd.to_datetime(chart_df['TrainingStart'])
                chart_df['TrainingEnd'] = pd.to_datetime(chart_df['TrainingEnd'])

                fig = px.timeline(
                    chart_df,
                    x_start="TrainingStart",
                    x_end="TrainingEnd",
                    y="MU_Name",
                    color="Status",
                    hover_data=[
                        "Agent_FullName",
                        "Skill",
                        "TrainingDurationMinutes"
                    ]
                )

                fig.update_yaxes(autorange="reversed")

                st.plotly_chart(fig, use_container_width=True)

            # =========================
            # Downloads
            # =========================

            st.subheader("⬇️ Download Results")

            # Excel export handled below using ExcelWriter

            output_file = "training_schedule.xlsx"

            with pd.ExcelWriter(output_file, engine='openpyxl') as writer:
                scheduled_df.to_excel(writer, sheet_name='Scheduled', index=False)
                unscheduled_df.to_excel(writer, sheet_name='Unscheduled', index=False)

            with open(output_file, "rb") as file:
                st.download_button(
                    label="📥 Download Excel Schedule",
                    data=file,
                    file_name=output_file,
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                )

            if not unscheduled_df.empty:
                st.subheader("⚠️ Unscheduled Agents")
                st.dataframe(unscheduled_df, use_container_width=True)

    except Exception as e:
        st.error(f"Error: {str(e)}")