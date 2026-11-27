from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

import pandas as pd
from openpyxl import load_workbook

from src.config.settings import MAX_FILE_MB, MAX_ROWS
from src.schema import COLUMNS, ROW, header_key, is_blank

MAX_EXPANDED_BYTES = 50 * 1024**2
MAX_COLUMNS = 64


class SpreadsheetError(ValueError):
    """Arquivo incompatível com o formato esperado."""


def load_spreadsheet(content: bytes, filename: str) -> pd.DataFrame:
    if Path(filename).suffix.lower() != ".xlsx" or not content:
        raise SpreadsheetError("Envie um arquivo .xlsx válido.")
    if len(content) > MAX_FILE_MB * 1024**2:
        raise SpreadsheetError(f"O arquivo excede {MAX_FILE_MB} MB.")
    try:
        with ZipFile(BytesIO(content)) as archive:
            members = archive.infolist()
            if len(members) > 1_000 or sum(item.file_size for item in members) > MAX_EXPANDED_BYTES:
                raise SpreadsheetError("A estrutura compactada da planilha excede os limites.")
        workbook = load_workbook(BytesIO(content), read_only=True, keep_links=False)
        try:
            if not workbook.worksheets:
                raise SpreadsheetError("O arquivo precisa conter uma aba de dados.")
            return read_sheet(workbook.worksheets[0])
        finally:
            workbook.close()
    except SpreadsheetError:
        raise
    except Exception:
        raise SpreadsheetError("Não foi possível ler o arquivo Excel. Verifique se está íntegro.") from None


def read_sheet(sheet: object) -> pd.DataFrame:
    if (sheet.max_column or 0) > MAX_COLUMNS or (sheet.max_row or 0) > MAX_ROWS + 1:
        raise SpreadsheetError(f"A primeira aba aceita até {MAX_ROWS} linhas de dados e {MAX_COLUMNS} colunas.")
    sheet.reset_dimensions()
    rows = sheet.iter_rows(values_only=True)
    headers = next(rows, ())
    if len(headers) > MAX_COLUMNS:
        raise SpreadsheetError(f"A primeira aba aceita até {MAX_COLUMNS} colunas.")
    keys = [header_key(value) for value in headers]
    required = {header_key(column): column for column in COLUMNS}
    missing = [column for key, column in required.items() if key not in keys]
    if missing:
        raise SpreadsheetError("Colunas obrigatórias ausentes: " + ", ".join(missing))
    if any(keys.count(key) > 1 for key in required):
        raise SpreadsheetError("Existem cabeçalhos obrigatórios repetidos.")
    indexes = [keys.index(header_key(column)) for column in COLUMNS]
    records = []
    for number, row in enumerate(rows, start=2):
        if number > MAX_ROWS + 1 or len(row) > MAX_COLUMNS:
            raise SpreadsheetError("A primeira aba excede o limite de linhas ou colunas.")
        values = [row[index] if index < len(row) else None for index in indexes]
        if any(not is_blank(value) for value in values):
            records.append([number, *values])
    if not records:
        raise SpreadsheetError("A primeira aba precisa conter pelo menos um lançamento.")
    return pd.DataFrame(records, columns=[ROW, *COLUMNS], dtype=object)
