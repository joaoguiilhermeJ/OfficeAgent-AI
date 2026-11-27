from datetime import date
from decimal import Decimal
from io import BytesIO

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

from src.schema import VALUE, is_blank, parse_cents
from src.tools.duplicates import find_duplicates
from src.tools.expenses import expenses_by_category, expenses_by_supplier, financial_summary
from src.tools.payments import find_overdue
from src.tools.validation import find_issues

CURRENCY_FORMAT = '[$R$-416] #,##0.00'
SUMMARY_LABELS = {
    "registros": "Registros",
    "total_centavos": "Despesas registradas",
    "pago_centavos": "Valor pago",
    "pendente_centavos": "Valor pendente",
    "status_indefinido_centavos": "Valor com status indefinido",
    "pagamentos_pendentes": "Pagamentos pendentes",
    "pagamentos_vencidos": "Pagamentos vencidos",
    "vencido_centavos": "Valor vencido",
}


def summary_table(summary: dict[str, int]) -> pd.DataFrame:
    return pd.DataFrame(
        [
            (SUMMARY_LABELS[key], Decimal(value) / 100, None)
            if key.endswith("_centavos") else (SUMMARY_LABELS[key], None, value)
            for key, value in summary.items()
        ],
        columns=["Indicador", VALUE, "Quantidade"],
        dtype=object,
    )


def write_table(workbook: Workbook, title: str, frame: pd.DataFrame) -> None:
    sheet = workbook.create_sheet(title)
    sheet.append(list(frame.columns))
    money_column = frame.columns.get_loc(VALUE) if VALUE in frame else -1
    widths = [len(column) for column in frame.columns]
    for row_number, row in enumerate(frame.itertuples(index=False, name=None), start=2):
        for index, value in enumerate(row):
            if is_blank(value):
                continue
            cell = sheet.cell(row_number, index + 1, value)
            if isinstance(value, str):
                cell.data_type = "s"
            if index == money_column:
                if not isinstance(value, Decimal):
                    cents = parse_cents(value)
                    if cents is not None:
                        cell.value = Decimal(cents) / 100
                if isinstance(cell.value, Decimal):
                    cell.number_format = CURRENCY_FORMAT
            widths[index] = max(widths[index], min(len(str(cell.value)), 60))
    for cell in sheet[1]:
        cell.fill = PatternFill("solid", fgColor="17445A")
        cell.font = Font(bold=True, color="FFFFFF")
    for index, width in enumerate(widths, start=1):
        sheet.column_dimensions[get_column_letter(index)].width = max(12, width + 4)
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions


def export_report(frame: pd.DataFrame, today: date) -> bytes:
    workbook = Workbook()
    workbook.remove(workbook.active)
    tables = {
        "Resumo financeiro": summary_table(financial_summary(frame, today)),
        "Possíveis duplicidades": find_duplicates(frame),
        "Pagamentos vencidos": find_overdue(frame, today),
        "Inconsistências": find_issues(frame),
        "Despesas por fornecedor": expenses_by_supplier(frame),
        "Despesas por categoria": expenses_by_category(frame),
    }
    for title, table in tables.items():
        write_table(workbook, title, table)
    output = BytesIO()
    workbook.save(output)
    return output.getvalue()
