from datetime import date
from decimal import Decimal
from hashlib import sha256
from io import BytesIO

import pandas as pd
import streamlit as st
from openai import OpenAI

from scripts.generate_sample import generate_sample
from src.agent.orchestrator import ask_agent
from src.agent.registry import TOOLS, ToolResult
from src.config.settings import MAX_FILE_MB, MAX_PROMPT_LENGTH, business_date, settings
from src.schema import VALUE, format_brl
from src.services.excel_service import SpreadsheetError, load_spreadsheet
from src.services.report_service import summary_table
from src.tools.expenses import financial_summary
from src.tools.validation import find_issues

QUESTIONS = (
    "Identifique pagamentos atrasados e possíveis duplicidades.",
    "Quais são as despesas por fornecedor?",
    "Gere um resumo financeiro.",
)
EXCEL_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def display_table(frame: pd.DataFrame, limit: int | None = None) -> None:
    visible = frame if limit is None else frame.head(limit)
    # Dados com tipos mistos são exibidos como texto para preservar o conteúdo original.
    st.dataframe(visible.fillna("").astype(str), width="stretch", hide_index=True)


def select_spreadsheet(today: date) -> tuple[str, bytes] | None:
    st.sidebar.header("Planilha")
    source = st.sidebar.radio("Origem dos dados", ["Demonstração", "Enviar arquivo"])
    if source == "Demonstração":
        if st.session_state.get("sample_date") != today:
            sample = BytesIO()
            generate_sample(sample, today)
            st.session_state.sample_data = sample.getvalue()
            st.session_state.sample_date = today
        st.sidebar.download_button(
            "Baixar planilha fictícia", st.session_state.sample_data, "sample.xlsx", EXCEL_MIME,
        )
        return "sample.xlsx", st.session_state.sample_data
    uploaded = st.sidebar.file_uploader(f"Arquivo .xlsx de até {MAX_FILE_MB} MB", type=["xlsx"])
    return (uploaded.name, uploaded.getvalue()) if uploaded else None


def active_frame(source: tuple[str, bytes], today: date) -> pd.DataFrame:
    filename, content = source
    spreadsheet_id = (filename, sha256(content).digest(), today)
    if st.session_state.get("spreadsheet_id") != spreadsheet_id:
        frame = load_spreadsheet(content, filename)
        st.session_state.update(
            spreadsheet_id=spreadsheet_id,
            frame=frame,
            summary=financial_summary(frame, today),
            issues=find_issues(frame),
            history=[],
            chat=[],
            results={},
            report=None,
        )
    return st.session_state.frame


def save_results(results: dict[str, ToolResult], origin: str) -> None:
    for name, result in results.items():
        st.session_state.history.append({"Ferramenta": TOOLS[name].label, "Origem": origin})
        if isinstance(result, bytes):
            st.session_state.report = result
        else:
            st.session_state.results[name] = result


def render_metrics() -> None:
    summary = st.session_state.summary
    total, paid, pending, overdue = st.columns(4)
    total.metric("Despesas registradas", format_brl(summary["total_centavos"]))
    paid.metric("Valor pago", format_brl(summary["pago_centavos"]))
    pending.metric("Valor pendente", format_brl(summary["pendente_centavos"]))
    overdue.metric("Pagamentos vencidos", summary["pagamentos_vencidos"])


def manual_tools(frame: pd.DataFrame, today: date) -> None:
    selected = st.multiselect(
        "Ferramentas", list(TOOLS), format_func=lambda name: TOOLS[name].label, key="manual_selection",
    )
    if st.button("Executar ferramentas", disabled=not selected, type="primary"):
        for name in selected:
            try:
                result = TOOLS[name].run(frame, today)
                save_results({name: result}, "Manual")
            except (OSError, ValueError, TypeError, OverflowError):
                st.error(f"Falha ao executar {TOOLS[name].label.lower()}.")


def render_chat(frame: pd.DataFrame, today: date, api_key: str, model: str) -> None:
    st.markdown("#### Converse com o agente")
    st.caption("A pergunta e os indicadores agregados das ferramentas são enviados à OpenAI.")
    st.caption("Sugestões de perguntas")
    for message in st.session_state.chat:
        with st.chat_message(message["role"]):
            st.text(message["content"])
    selected = None
    for index, example in enumerate(QUESTIONS):
        if st.button(example, key=f"question_{index}"):
            selected = example
    typed = st.chat_input("O que você quer conferir na planilha?", max_chars=MAX_PROMPT_LENGTH)
    question = typed or selected
    if question:
        with st.spinner("Executando auditoria…"):
            with OpenAI(api_key=api_key, max_retries=0, timeout=25) as client:
                answer, results = ask_agent(client, model, question, frame, today)
        save_results(results, "Agente")
        st.session_state.chat.extend([
            {"role": "user", "content": question}, {"role": "assistant", "content": answer},
        ])
        st.rerun()


def render_results() -> None:
    for name, result in st.session_state.results.items():
        with st.expander(TOOLS[name].label, expanded=True):
            table = summary_table(result) if isinstance(result, dict) else result
            if table.empty:
                st.info("Nenhum resultado para esta ferramenta.")
            else:
                if VALUE in table:
                    table = table.assign(**{
                        VALUE: table[VALUE].map(
                            lambda value: format_brl(int(value * 100)) if isinstance(value, Decimal) else value
                        )
                    })
                display_table(table)
    if st.session_state.report:
        st.download_button("Baixar relatório Excel", st.session_state.report, "officeagent-relatorio.xlsx", EXCEL_MIME)


def main() -> None:
    st.set_page_config(page_title="OfficeAgent AI", layout="wide")
    st.title("OfficeAgent AI")
    st.caption("Auditoria de despesas e pagamentos em planilhas administrativas")
    today = business_date()
    api_key, model = settings()
    use_ai = bool(api_key) and st.sidebar.toggle("Usar agente de IA", value=True)
    st.sidebar.caption("Agente de IA ativo" if use_ai else "Modo demonstração · execução manual sem IA")
    source = select_spreadsheet(today)
    if source is None:
        st.info("Envie uma planilha .xlsx ou selecione a demonstração na barra lateral.")
        return
    try:
        frame = active_frame(source, today)
    except SpreadsheetError as error:
        st.error(str(error))
        return
    render_metrics()
    audit, preview, issues, history = st.tabs(["Auditoria", "Prévia da planilha", "Inconsistências", "Histórico"])
    with audit:
        if use_ai:
            render_chat(frame, today, api_key, model)
            with st.expander("Executar ferramentas manualmente"):
                manual_tools(frame, today)
        else:
            st.info("Modo demonstração sem IA. Selecione as análises que deseja executar.")
            st.caption("Exemplos de perguntas para o modo com IA")
            for question in QUESTIONS:
                st.text(question)
            manual_tools(frame, today)
        render_results()
    with preview:
        st.caption(f"{source[0]} · mostrando até 100 de {len(frame):,} registros")
        display_table(frame, limit=100)
    with issues:
        table = st.session_state.issues
        if table.empty:
            st.success("Nenhum problema de preenchimento, valor, data ou status encontrado.")
        else:
            display_table(table)
    with history:
        if st.session_state.history:
            display_table(pd.DataFrame(st.session_state.history))
        else:
            st.info("Execute uma ferramenta para iniciar o histórico.")


if __name__ == "__main__":
    main()
