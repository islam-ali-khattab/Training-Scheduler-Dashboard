

import pandas as pd
from datetime import datetime, timedelta

from utils import (
    parse_skill_count,
    combine_date_and_time,
    count_overlaps
)



def generate_training_schedule(
    df,
    training_window_start,
    training_window_end,
    base_duration,
    concurrent_limit,
    skill_multiplier,
    slot_interval,
    allow_outside_window,
    excluded_ranges,
    progress_bar
):

    scheduled_rows = []
    unscheduled_rows = []

    # Track agents that failed scheduling attempts
    failed_agents = {}

    # Track sessions by MU_Name + c_date
    session_tracker = {}

    # IMPORTANT:
    # Prevent scheduling same agent multiple times
    scheduled_agents = set()

    # Sort by earliest dates first
    df = df.sort_values(by=['c_date', 'ShiftStart'])

    total_rows = len(df)

    for index, row in df.iterrows():

        progress_bar.progress((index + 1) / total_rows)

        try:

            # =========================
            # Unique Agent Identification
            # =========================

            agent_id = row.get('CCMS_ID')

            if pd.isna(agent_id):
                agent_id = row.get('Agent_FullName')

            # Skip if already scheduled
            if agent_id in scheduled_agents:
                continue

            # Save latest row reference for failed scheduling tracking
            failed_agents[agent_id] = row.to_dict()

            # =========================
            # Shift Parsing
            # =========================

            shift_start = combine_date_and_time(
                row['c_date'],
                row['ShiftStart']
            )

            shift_end = combine_date_and_time(
                row['c_date'],
                row['ShiftEnd']
            )

            # Handle overnight shifts
            if shift_end <= shift_start:
                shift_end += timedelta(days=1)

            # =========================
            # Training Window
            # =========================

            training_window_start_dt = datetime.combine(
                shift_start.date(),
                training_window_start
            )

            training_window_end_dt = datetime.combine(
                shift_start.date(),
                training_window_end
            )

            # Handle overnight training windows
            if training_window_end_dt <= training_window_start_dt:
                training_window_end_dt += timedelta(days=1)

            allowed_start = max(
                shift_start,
                training_window_start_dt
            )

            allowed_end = min(
                shift_end,
                training_window_end_dt
            )

            if allowed_start >= allowed_end:

                if allow_outside_window:
                    allowed_start = shift_start
                    allowed_end = shift_end
                else:
                    failed_agents[agent_id]['Status'] = 'Shift Outside Training Window'
                    continue

            # =========================
            # Skill Duration Logic
            # =========================

            skill_count = parse_skill_count(row['Skill'])

            duration_minutes = base_duration

            if skill_multiplier:
                duration_minutes *= skill_count

            duration = timedelta(minutes=duration_minutes)

            # =========================
            # Overlap Tracker
            # =========================

            mu_name = str(row['MU_Name'])
            c_date = str(row['c_date'])

            tracker_key = f"{mu_name}_{c_date}"

            if tracker_key not in session_tracker:
                session_tracker[tracker_key] = []

            existing_sessions = session_tracker[tracker_key]

            # =========================
            # Slot Search
            # =========================

            current_slot = allowed_start

            assigned = False

            while current_slot + duration <= allowed_end:

                proposed_end = current_slot + duration

                # Prevent overlap with excluded ranges
                excluded_overlap = False

                for excluded_start, excluded_end in excluded_ranges:

                    excluded_start_dt = datetime.combine(
                        current_slot.date(),
                        excluded_start
                    )

                    excluded_end_dt = datetime.combine(
                        current_slot.date(),
                        excluded_end
                    )

                    if max(current_slot, excluded_start_dt) < min(proposed_end, excluded_end_dt):
                        excluded_overlap = True
                        break

                if excluded_overlap:
                    current_slot += timedelta(minutes=slot_interval)
                    continue

                overlap_count = count_overlaps(
                    existing_sessions,
                    current_slot,
                    proposed_end
                )

                # Respect concurrency limit
                if overlap_count < concurrent_limit:

                    session_tracker[tracker_key].append({
                        'start': current_slot,
                        'end': proposed_end
                    })

                    output_row = {
                        'CCMS_ID': row['CCMS_ID'],
                        'Agent_FullName': row['Agent_FullName'],
                        'c_date': row['c_date'],
                        'MU_Name': row['MU_Name'],
                        'Skill': row['Skill'],
                        'SkillCount': skill_count,
                        'ShiftStart': shift_start,
                        'ShiftEnd': shift_end,
                        'TrainingStart': current_slot,
                        'TrainingEnd': proposed_end,
                        'TrainingDurationMinutes': duration_minutes,
                        'Status': 'Scheduled'
                    }

                    scheduled_rows.append(output_row)

                    # IMPORTANT:
                    # Prevent future scheduling for same agent
                    scheduled_agents.add(agent_id)

                    assigned = True
                    break

                current_slot += timedelta(minutes=slot_interval)

            # =========================
            # No Available Slot
            # =========================

            if not assigned:
                continue

        except Exception:
            continue

    # Build unscheduled list ONLY for agents never scheduled at all
    for agent_id, failed_row in failed_agents.items():

        if agent_id not in scheduled_agents:
            if 'Status' not in failed_row:
                failed_row['Status'] = 'No Available Slot'
            unscheduled_rows.append(failed_row)

    scheduled_df = pd.DataFrame(scheduled_rows)
    unscheduled_df = pd.DataFrame(unscheduled_rows)

    stats = {
        'scheduled': len(scheduled_df),
        'unscheduled': len(unscheduled_df),
        'total': len(df),
        'unique_agents_scheduled': len(scheduled_df)
    }

    return scheduled_df, unscheduled_df, stats
