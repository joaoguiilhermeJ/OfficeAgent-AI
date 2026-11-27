from collections.abc import Callable
from dataclasses import dataclass
from datetime import date

import pandas as pd
from openai.types.responses import FunctionToolParam

from src.services.report_service import export_report
from src.tools.duplicates import find_duplicates
from src.tools.expenses import expenses_by_category, expenses_by_supplier, financial_summary
from src.tools.payments import find_overdue
from src.tools.validation import find_invalid_values, find_missing

ToolResult = pd.DataFrame | dict[str, int] | bytes


@dataclass(frozen=True)
class Tool:
    label: str
    description: str
    run: Callable[[pd.DataFrame, date], ToolResult]


TOOLS = {
    "find_duplicates": Tool(
        "Possíveis duplicidades", "Lista linhas com fornecedor, número da nota e valor coincidentes.",
        lambda frame, _: find_duplicates(frame),
    ),
    "find_overdue": Tool(
        "Pagamentos vencidos", "Encontra pagamentos pendentes com vencimento anterior a hoje.",
        find_overdue,
    ),
    "find_missing": Tool(
        "Campos obrigatórios vazios", "Identifica campos obrigatórios que precisam ser preenchidos.",
        lambda frame, _: find_missing(frame),
    ),
    "find_invalid_values": Tool(
        "Valores inválidos", "Identifica valores monetários inválidos.",
        lambda frame, _: find_invalid_values(frame),
    ),
    "expenses_by_supplier": Tool(
        "Despesas por fornecedor", "Calcula totais por fornecedor. Os nomes e valores por grupo aparecem na interface.",
        lambda frame, _: expenses_by_supplier(frame),
    ),
    "expenses_by_category": Tool(
        "Despesas por categoria", "Calcula totais por categoria. Os nomes e valores por grupo aparecem na interface.",
        lambda frame, _: expenses_by_category(frame),
    ),
    "financial_summary": Tool(
        "Resumo financeiro", "Calcula totais, valores pagos, pendentes e vencidos.",
        financial_summary,
    ),
    "export_report": Tool(
        "Gerar relatório Excel", "Gera o relatório completo e disponibiliza o download na interface.",
        export_report,
    ),
}


def tool_definitions() -> list[FunctionToolParam]:
    return [
        {
            "type": "function",
            "name": name,
            "description": tool.description,
            "strict": True,
            "parameters": {"type": "object", "properties": {}, "required": [], "additionalProperties": False},
        }
        for name, tool in TOOLS.items()
    ]
