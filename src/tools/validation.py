import pandas as pd

from src.schema import COLUMNS, DUE, ID, ISSUED, ROW, STATUS, VALUE, is_blank, parse_cents, parse_date, payment_state

ISSUE_COLUMNS = [ROW, ID, "Campo", "Motivo", "Conteúdo"]


def find_missing(frame: pd.DataFrame) -> pd.DataFrame:
    issues = [
        (row[ROW], row[ID], column, "Campo obrigatório vazio", None)
        for row in frame.to_dict("records")
        for column in COLUMNS if is_blank(row[column])
    ]
    return pd.DataFrame(issues, columns=ISSUE_COLUMNS)


def find_invalid_values(frame: pd.DataFrame) -> pd.DataFrame:
    issues = [
        (row[ROW], row[ID], VALUE, "Valor inválido", row[VALUE])
        for row in frame[[ROW, ID, VALUE]].to_dict("records")
        if not is_blank(row[VALUE]) and parse_cents(row[VALUE]) is None
    ]
    return pd.DataFrame(issues, columns=ISSUE_COLUMNS)


def find_issues(frame: pd.DataFrame) -> pd.DataFrame:
    other = []
    for row in frame[[ROW, ID, ISSUED, DUE, STATUS]].to_dict("records"):
        for column in (ISSUED, DUE):
            if not is_blank(row[column]) and parse_date(row[column]) is None:
                other.append((row[ROW], row[ID], column, "Data inválida", row[column]))
        if not is_blank(row[STATUS]) and payment_state(row[STATUS]) == "unknown":
            other.append((row[ROW], row[ID], STATUS, "Status desconhecido", row[STATUS]))
    return pd.concat(
        [find_missing(frame), find_invalid_values(frame), pd.DataFrame(other, columns=ISSUE_COLUMNS)],
        ignore_index=True,
    ).sort_values(ROW, kind="stable")
