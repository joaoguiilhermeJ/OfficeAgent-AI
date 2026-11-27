from datetime import date

import pandas as pd

from src.schema import DUE, STATUS, parse_date, payment_state


def find_overdue(frame: pd.DataFrame, today: date) -> pd.DataFrame:
    def is_overdue(value: object) -> bool:
        due = parse_date(value)
        return due is not None and due < today

    mask = frame[STATUS].map(payment_state).eq("pending") & frame[DUE].map(is_overdue)
    return frame.loc[mask].copy()
