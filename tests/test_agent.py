from datetime import date
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import Mock

import httpx
from openai import APIConnectionError

from scripts.generate_sample import generate_sample
from src.agent.orchestrator import ask_agent
from src.config.settings import MAX_TOOL_CALLS
from src.services.excel_service import load_spreadsheet

TODAY = date(2026, 11, 27)


def function_call(name: str, index: int, arguments: str = "{}"):
    return SimpleNamespace(type="function_call", name=name, call_id=f"call_{index}", arguments=arguments)


def test_agent_uses_multiple_tools_and_sends_only_counts():
    sample = BytesIO()
    generate_sample(sample, TODAY)
    frame = load_spreadsheet(sample.getvalue(), "sample.xlsx")
    client = Mock()
    inputs = []

    def respond(**kwargs):
        assert kwargs["store"] is False
        inputs.append(kwargs["input"].copy())
        if len(inputs) == 1:
            return SimpleNamespace(output=[function_call("find_duplicates", 1), function_call("find_overdue", 2)])
        return SimpleNamespace(output=[], output_text="Confira as tabelas.")

    client.responses.create.side_effect = respond
    answer, results = ask_agent(client, "model", "Verifique atrasos e duplicidades.", frame, TODAY)
    assert answer == "Confira as tabelas."
    assert set(results) == {"find_duplicates", "find_overdue"}
    assert "Fictíci" not in repr(inputs)
    assert inputs[1][-2]["output"] == '{"quantidade": 3}'


def test_agent_bounds_calls_and_rejects_unknown_tools():
    client = Mock()
    sample = BytesIO()
    generate_sample(sample, TODAY)
    frame = load_spreadsheet(sample.getvalue(), "sample.xlsx")
    client.responses.create.side_effect = [
        SimpleNamespace(output=[
            function_call("execute_code", 0),
            function_call("find_duplicates", 1, '{"code":"forbidden"}'),
            *[function_call("find_missing", i) for i in range(2, MAX_TOOL_CALLS)],
            function_call("export_report", MAX_TOOL_CALLS),
        ]),
        SimpleNamespace(output=[], output_text="Fim"),
    ]
    _, results = ask_agent(client, "model", "Audite.", frame, TODAY)
    assert list(results) == ["find_missing"]
    assert client.responses.create.call_args.kwargs["tools"] == []


def test_agent_handles_connection_error():
    client = Mock()
    client.responses.create.side_effect = APIConnectionError(request=httpx.Request("POST", "https://example.org"))
    answer, results = ask_agent(client, "model", "Audite.", None, TODAY)
    assert "comunicação" in answer
    assert results == {}
