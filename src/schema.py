"""Layout da planilha e normalização dos tipos de entrada."""

import re
import unicodedata
from datetime import date, datetime
from decimal import Decimal
from numbers import Real

import pandas as pd

ID, SUPPLIER, INVOICE, DESCRIPTION, CATEGORY, VALUE, ISSUED, DUE, STATUS = COLUMNS = (
    "ID", "Fornecedor", "Número da nota fiscal", "Descrição", "Categoria",
    "Valor", "Data de emissão", "Data de vencimento", "Status do pagamento",
)
ROW = "Linha no Excel"


def is_blank(value: object) -> bool:
    return bool(pd.isna(value)) or (isinstance(value, str) and not value.strip())


def normalized_text(value: object) -> str:
    return "" if is_blank(value) else " ".join(str(value).split()).casefold()


def header_key(value: object) -> str:
    return "".join(
        char for char in unicodedata.normalize("NFD", normalized_text(value))
        if not unicodedata.combining(char)
    )


def parse_cents(value: object) -> int | None:
    """Aceita células numéricas e texto monetário brasileiro."""
    if isinstance(value, bool) or is_blank(value):
        return None
    if isinstance(value, (Real, Decimal)):
        amount = Decimal(str(value))
    elif isinstance(value, str):
        text = value.strip().removeprefix("R$").strip()
        if not re.fullmatch(r"(?:[0-9]+|[0-9]{1,3}(?:\.[0-9]{3})+)(?:,[0-9]{1,2})?", text):
            return None
        digits = text.replace(".", "")
        if len(digits) > 16:
            return None
        amount = Decimal(digits.replace(",", "."))
    else:
        return None
    if not amount.is_finite() or not 0 < amount <= Decimal("9999999999.99"):
        return None
    cents = amount * 100
    return int(cents) if cents == cents.to_integral_value() else None


def parse_date(value: object) -> date | None:
    if is_blank(value):
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        for pattern in ("%d/%m/%Y", "%Y-%m-%d"):
            try:
                return datetime.strptime(value.strip(), pattern).date()
            except ValueError:
                continue
    return None


def payment_state(value: object) -> str:
    key = header_key(value)
    if key in {"pago", "paga", "concluido", "concluida", "quitado", "quitada"}:
        return "paid"
    if key in {"pendente", "em aberto", "nao pago", "nao paga", "vencido", "atrasado", "a pagar"}:
        return "pending"
    return "unknown"


def format_brl(cents: int) -> str:
    whole, fraction = divmod(cents, 100)
    return f"R$ {whole:,}".replace(",", ".") + f",{fraction:02d}"
