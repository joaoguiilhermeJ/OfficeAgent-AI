import json
from datetime import date

import pandas as pd
from openai import OpenAI, OpenAIError
from openai.types.responses import ResponseInputParam

from src.agent.prompts import INSTRUCTIONS
from src.agent.registry import TOOLS, ToolResult, tool_definitions
from src.config.settings import MAX_PROMPT_LENGTH, MAX_TOOL_CALLS
from src.schema import format_brl


def model_result(result: ToolResult) -> dict[str, str | int | bool]:
    if isinstance(result, bytes):
        return {"relatorio_disponivel": True}
    if isinstance(result, pd.DataFrame):
        return {"quantidade": len(result)}
    return {
        key.removesuffix("_centavos"): format_brl(value) if key.endswith("_centavos") else value
        for key, value in result.items()
    }


def accepts_arguments(arguments: str) -> bool:
    try:
        return json.loads(arguments) == {}
    except (ValueError, RecursionError):
        return False


def ask_agent(
    client: OpenAI,
    model: str,
    question: str,
    frame: pd.DataFrame,
    today: date,
) -> tuple[str, dict[str, ToolResult]]:
    if not question.strip() or len(question) > MAX_PROMPT_LENGTH:
        return f"Digite uma pergunta de até {MAX_PROMPT_LENGTH} caracteres.", {}
    messages: ResponseInputParam = [{"role": "user", "content": question}]
    results: dict[str, ToolResult] = {}
    remaining = MAX_TOOL_CALLS
    try:
        while True:
            response = client.responses.create(
                model=model, instructions=INSTRUCTIONS, input=messages, store=False,
                tools=tool_definitions() if remaining else [],
                max_output_tokens=1200,
            )
            calls = [item for item in response.output if item.type == "function_call"]
            if not calls:
                return response.output_text or "A resposta ficou indisponível. Consulte os resultados abaixo.", results
            if not remaining:
                return "Limite de ferramentas atingido. Consulte os resultados abaixo.", results
            messages.extend(response.output)
            for call in calls:
                output: dict[str, str | int | bool] = {"erro": "Limite de ferramentas atingido."}
                if remaining:
                    remaining -= 1
                    output = {"erro": "Ferramenta ou argumentos inválidos."}
                    if call.name in TOOLS and accepts_arguments(call.arguments):
                        try:
                            if call.name not in results:
                                results[call.name] = TOOLS[call.name].run(frame, today)
                            output = model_result(results[call.name])
                        except (ValueError, OSError, TypeError, OverflowError):
                            output = {"erro": "Falha ao executar a ferramenta."}
                messages.append({
                    "type": "function_call_output", "call_id": call.call_id,
                    "output": json.dumps(output, ensure_ascii=False),
                })
    except OpenAIError:
        return "A comunicação com a OpenAI falhou. Confira a configuração ou use o modo demonstração.", results
