import pandas as pd

from src.schema import INVOICE, SUPPLIER, VALUE, normalized_text, parse_cents


def find_duplicates(frame: pd.DataFrame) -> pd.DataFrame:
    keys = pd.DataFrame({
        SUPPLIER: frame[SUPPLIER].map(normalized_text),
        INVOICE: frame[INVOICE].map(normalized_text),
        VALUE: frame[VALUE].map(parse_cents),
    })
    complete = keys[SUPPLIER].ne("") & keys[INVOICE].ne("") & keys[VALUE].notna()
    return frame.loc[complete & keys.duplicated(keep=False)].copy()
