
import pandas as pd
from datetime import datetime, timedelta
import re


def parse_skill_count(skill_value):

    if pd.isna(skill_value):
        return 1

    skill_value = str(skill_value)

    split_skills = re.split(r'[/,;]', skill_value)

    cleaned = [s.strip() for s in split_skills if s.strip()]

    return max(len(cleaned), 1)



def combine_date_and_time(date_value, time_value):

    date_value = pd.to_datetime(date_value).date()

    if isinstance(time_value, str):
        time_value = pd.to_datetime(time_value).time()

    return datetime.combine(date_value, time_value)



def overlaps(start1, end1, start2, end2):

    return max(start1, start2) < min(end1, end2)



def count_overlaps(existing_sessions, start, end):

    count = 0

    for session in existing_sessions:

        if overlaps(
            start,
            end,
            session['start'],
            session['end']
        ):
            count += 1

    return count

