from datetime import date
from io import BytesIO

from unittest import TestCase
from openpyxl import Workbook, load_workbook

from scripts.generate_sample import generate_sample
from src.schema import COLUMNS, ROW, VALUE, parse_cents
from src.services.excel_service import SpreadsheetError, load_spreadsheet
from src.services.report_service import CURRENCY_FORMAT, export_report
from src.tools.duplicates import find_duplicates
from src.tools.expenses import expenses_by_category, expenses_by_supplier, financial_summary
from src.tools.payments import find_overdue
from src.tools.validation import find_invalid_values, find_issues, find_missing

TODAY = date(2026, 11, 27)


def make_workbook(headers: tuple = COLUMNS, rows: tuple = ()) -> bytes:
    workbook = Workbook()
    workbook.active.append(headers)
    for row in rows:
        workbook.active.append(row)
    stream = BytesIO()
    workbook.save(stream)
    return stream.getvalue()


def sample():
    stream = BytesIO()
    generate_sample(stream, TODAY)
    return load_spreadsheet(stream.getvalue(), "sample.xlsx")


MONEY_CASES = [
    ("R$ 1.234,56", 123456), ("1.234", 123400), ("30,5", 3050),
    (0.01, 1), (True, None), (0, None), (-5, None), ("12.34", None),
    ("1,234", None), (float("inf"), None), (10.005, None), (1e99, None),
]

class AuditTests(TestCase):
    def test_parse_cents(self):
        for value, expected in MONEY_CASES:
            with self.subTest(value=value):
                self.assertEqual(parse_cents(value), expected)


    def test_sample_covers_all_tools(self):
        frame = sample()
        assert len(frame) == 100
        assert find_duplicates(frame)[ROW].tolist() == [3, 4, 5]
        assert 13 in find_overdue(frame, TODAY)[ROW].tolist()
        assert len(find_missing(frame)) == 2
        assert len(find_invalid_values(frame)) == 2
        assert len(find_issues(frame)) == 4
        summary = financial_summary(frame, TODAY)
        assert summary["pago_centavos"] + summary["pendente_centavos"] == summary["total_centavos"]
        for group in (expenses_by_supplier, expenses_by_category):
            assert sum(group(frame)[VALUE]) * 100 == summary["total_centavos"]


    def test_audit_boundaries(self):
        rows = (
            (1, " Empresa  A ", "001", "Teste", "TI", "R$ 0,10", TODAY, "26/11/2026", "PENDENTE"),
            (2, "empresa a", "001", "Teste", "TI", 0.1, TODAY, "2026-11-27", "Pendente"),
            (3, "empresa a", "001", "Teste", "TI", "0,20", TODAY, "26/11/2026", "Concluído"),
            (4, "empresa a", "", "", "ti", "0,20", TODAY, "31/02/2026", "Outro"),
        )
        frame = load_spreadsheet(make_workbook(rows=rows), "input.xlsx")
        assert find_duplicates(frame)[ROW].tolist() == [2, 3]
        assert find_overdue(frame, TODAY)[ROW].tolist() == [2]
        assert financial_summary(frame, TODAY)["total_centavos"] == 60
        assert len(expenses_by_category(frame)) == 1
        assert set(find_issues(frame)["Motivo"]) == {"Campo obrigatório vazio", "Data inválida", "Status desconhecido"}


    def test_rejects_invalid_workbooks(self):
        cases = [
            (b"invalid", "input.xlsx", "íntegro"),
            (b"x", "input.xlsm", r"\.xlsx"),
            (b"x" * (5 * 1024**2 + 1), "input.xlsx", "excede"),
            (make_workbook(("ID",)), "input.xlsx", "ausentes"),
            (make_workbook((*COLUMNS, "fornecedor")), "input.xlsx", "repetidos"),
            (make_workbook(), "input.xlsx", "lançamento"),
        ]
        for content, name, error in cases:
            with self.subTest(error=error), self.assertRaisesRegex(SpreadsheetError, error):
                load_spreadsheet(content, name)


    def test_report_has_six_sheets_and_preserves_literal_text(self):
        rows = ((1, '=HYPERLINK("https://example.org")', "0001", "@valor", "+grupo",
                 "R$ 0,15", TODAY, "26/11/2026", "Pendente"),)
        frame = load_spreadsheet(make_workbook(rows=rows), "input.xlsx")
        workbook = load_workbook(BytesIO(export_report(frame, TODAY)))
        assert workbook.sheetnames == [
            "Resumo financeiro", "Possíveis duplicidades", "Pagamentos vencidos",
            "Inconsistências", "Despesas por fornecedor", "Despesas por categoria",
        ]
        assert all(sheet.auto_filter.ref and sheet.freeze_panes == "A2" for sheet in workbook)
        assert all(cell.data_type != "f" for sheet in workbook for row in sheet for cell in row)
        assert workbook["Despesas por fornecedor"]["A2"].value == rows[0][1]
        assert workbook["Despesas por fornecedor"]["B2"].value == 0.15
        assert workbook["Despesas por fornecedor"]["B2"].number_format == CURRENCY_FORMAT
        assert frame.iloc[0][VALUE] == "R$ 0,15"
