
import pandas as pd

REQUIRED_COLUMNS = [
    'ShiftStart',
    'ShiftEnd',
    'CCMS_ID',
    'Agent_FullName',
    'c_date',
    'MU_Name',
    'Skill'
]


def load_and_validate_file(uploaded_file):

    df = pd.read_excel(uploaded_file)

    df.columns = [col.strip() for col in df.columns]

    missing_columns = [
        col for col in REQUIRED_COLUMNS
        if col not in df.columns
    ]

    if missing_columns:
        raise Exception(
            f"Missing required columns: {missing_columns}"
        )

    return df
