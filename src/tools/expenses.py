from collections import defaultdict
from datetime import date
from decimal import Decimal

import pandas as pd

from src.schema import CATEGORY, STATUS, SUPPLIER, VALUE, normalized_text, parse_cents, payment_state
from src.tools.payments import find_overdue


def sum_cents(values: pd.Series) -> int:
    return sum(parse_cents(value) or 0 for value in values)


def group_expenses(frame: pd.DataFrame, column: str) -> pd.DataFrame:
    totals: dict[str, int] = defaultdict(int)
    labels: dict[str, str] = {}
    for label, value in frame[[column, VALUE]].itertuples(index=False, name=None):
        cents = parse_cents(value)
        if cents is not None:
            key = normalized_text(label)
            labels.setdefault(key, " ".join(str(label).split()) if key else "(Em branco)")
            totals[key] += cents
    return pd.DataFrame(
        [(labels[key], Decimal(cents) / 100) for key, cents in sorted(totals.items(), key=lambda pair: (-pair[1], pair[0]))],
        columns=[column, VALUE],
    )


def expenses_by_supplier(frame: pd.DataFrame) -> pd.DataFrame:
    return group_expenses(frame, SUPPLIER)


def expenses_by_category(frame: pd.DataFrame) -> pd.DataFrame:
    return group_expenses(frame, CATEGORY)


def financial_summary(frame: pd.DataFrame, today: date) -> dict[str, int]:
    states = frame[STATUS].map(payment_state)
    overdue = find_overdue(frame, today)
    return {
        "registros": len(frame),
        "total_centavos": sum_cents(frame[VALUE]),
        "pago_centavos": sum_cents(frame.loc[states.eq("paid"), VALUE]),
        "pendente_centavos": sum_cents(frame.loc[states.eq("pending"), VALUE]),
        "status_indefinido_centavos": sum_cents(frame.loc[states.eq("unknown"), VALUE]),
        "pagamentos_pendentes": int(states.eq("pending").sum()),
        "pagamentos_vencidos": len(overdue),
        "vencido_centavos": sum_cents(overdue[VALUE]),
    }
