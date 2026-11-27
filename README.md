# OfficeAgent AI

OfficeAgent AI é uma aplicação Streamlit para auditar despesas e pagamentos registrados em planilhas Excel. A partir de um arquivo `.xlsx`, o sistema gera indicadores, listas de conferência com referência à linha de origem e um relatório para download.

## Problema

Na rotina administrativa, conferir notas fiscais e pagamentos exige cruzar fornecedores, valores, vencimentos e status em várias linhas de uma planilha. Filtros e fórmulas aplicados manualmente precisam ser refeitos a cada arquivo e dificultam tanto a identificação de lançamentos suspeitos quanto a reprodução da conferência.

## Solução

As regras de auditoria são implementadas em Python e executadas sobre a planilha carregada no servidor da aplicação. No modo demonstração, o usuário seleciona as análises na interface. No modo com IA, o modelo interpreta a pergunta em português, solicita a execução de ferramentas registradas e redige uma resposta a partir dos resultados resumidos.

## Funcionalidades

- Upload de `.xlsx`, prévia dos primeiros 100 lançamentos e indicadores de despesas registradas, valores pagos e pendentes e quantidade de pagamentos vencidos.
- Identificação de possíveis duplicidades por fornecedor, número da nota fiscal e valor. Os lançamentos sinalizados continuam nos totais e ficam disponíveis para conferência.
- Identificação de pagamentos pendentes com vencimento anterior à data de referência em `America/Fortaleza`.
- Validação de campos obrigatórios e valores monetários, com indicação de datas inválidas e status desconhecidos na aba **Inconsistências**.
- Totais por fornecedor e categoria e resumo financeiro. Os cálculos usam centavos inteiros e excluem valores monetários inválidos.
- Exportação de um relatório Excel com seis abas, filtros e formatação monetária.
- Chat em português com seleção de ferramentas pela OpenAI e histórico de execuções manuais e do agente na sessão.

## Tecnologias

| Tecnologia | Responsabilidade |
| --- | --- |
| Python | Regras de auditoria, normalização dos dados e orquestração |
| Streamlit | Interface, upload, estado da sessão e downloads |
| pandas | Estrutura tabular, filtros e agrupamentos |
| openpyxl e defusedxml | Leitura e escrita de Excel, com proteção adicional na análise do XML de entrada |
| SDK da OpenAI | Integração com a Responses API e chamadas de ferramentas |
| python-dotenv | Carregamento das variáveis de configuração do arquivo `.env` |
| pytest | Execução dos testes automatizados |

## Arquitetura

~~~text
app.py                 # Interface e estado da sessão
src/
├── schema.py          # Layout e normalização de valores, datas e status
├── config/            # Configuração, limites e data de referência
├── services/          # Leitura da planilha e exportação do relatório
├── tools/             # Regras e cálculos de auditoria
└── agent/             # Instruções, registro de ferramentas e orquestração
scripts/               # Gerador da planilha fictícia
data/                  # Planilha de exemplo
tests/                 # Testes das regras, do Excel e do agente
~~~

## Funcionamento do agente

~~~mermaid
flowchart TD
    A["Pergunta no Streamlit"] --> B["Responses API interpreta a solicitação"]
    B --> C{"O modelo solicitou ferramentas?"}
    C -->|Sim| D["Orquestrador valida nome, argumentos e limite"]
    D -->|Válida| E["Ferramenta Python analisa a planilha em memória"]
    D -->|Rejeitada| F["Orquestrador devolve mensagem de erro à API"]
    E --> G["Contagem, totais ou indicador retornam à API"]
    G --> B
    F --> B
    E --> H["Tabelas ou relatório ficam disponíveis no Streamlit"]
    C -->|Não| I["Streamlit exibe a resposta em português"]
~~~

As ferramentas são anunciadas enquanto houver chamadas disponíveis. A interface também oferece execução manual das mesmas ferramentas, inclusive quando o agente está ativo. [Documentação oficial de chamadas de ferramentas](https://developers.openai.com/api/docs/guides/function-calling).

## Segurança

- A planilha, os resultados detalhados e o relatório são processados em memória no servidor Streamlit. No modo com IA, a OpenAI recebe o texto da pergunta e resultados resumidos das ferramentas, como contagens, totais financeiros ou a indicação de que o relatório está disponível. O arquivo, as linhas e os nomes de fornecedores e categorias ficam na aplicação. Evite incluir dados sensíveis no texto da pergunta.
- A chave da API é lida no servidor a partir do ambiente ou de `.env`. O Git ignora `.env`, e o arquivo `.env.example` contém apenas a configuração de exemplo.
- O orquestrador aceita apenas as oito ferramentas cadastradas, com argumentos vazios e até oito chamadas por solicitação. As ações se limitam a consultar os dados e gerar um novo relatório. A planilha original é aberta em modo somente leitura e com links externos desabilitados.
- O leitor valida o tipo e o tamanho do arquivo e limita o conteúdo descompactado a 50 MiB e 1.000 entradas. Fórmulas são lidas como texto e, na exportação, strings são gravadas como células de texto.

## Instalação e execução

Com Python instalado, execute na raiz do projeto. Os comandos abaixo usam Bash. O ambiente verificado usa Python 3.14.10.

~~~bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run app.py
~~~

Abra `http://localhost:8501`.

### Formato da planilha

O arquivo deve ter até 5 MB. A primeira aba deve conter os cabeçalhos na primeira linha e até 10.000 linhas de dados e 64 colunas. Os campos obrigatórios são **ID**, **Fornecedor**, **Número da nota fiscal**, **Descrição**, **Categoria**, **Valor**, **Data de emissão**, **Data de vencimento** e **Status do pagamento**.

Use valores positivos com até duas casas decimais, em células numéricas ou no formato brasileiro, como `R$ 1.234,56`. Datas podem ser células de data do Excel ou texto em `DD/MM/AAAA` ou `AAAA-MM-DD`. Para o status, use valores como `Pendente`, `Em aberto`, `Pago` ou `Concluído`. Guarde números de nota com zeros à esquerda como texto.

## Modo demonstração

1. Inicie a aplicação sem configurar `OPENAI_API_KEY`. Se já existir uma chave, desative **Usar agente de IA** na barra lateral.
2. Selecione **Demonstração** para trabalhar com 100 lançamentos fictícios, gerados com datas relativas ao dia da execução. Para testar um arquivo próprio com as mesmas ferramentas manuais, selecione **Enviar arquivo**.
3. Em **Auditoria**, escolha as ferramentas e clique em **Executar ferramentas**. Para exportar, selecione **Gerar relatório Excel** e depois clique em **Baixar relatório Excel**.

Nesse modo, o fluxo de auditoria é manual e dispensa chamadas à OpenAI. A planilha fictícia também está disponível para download na barra lateral e como [exemplo no repositório](data/sample.xlsx).

## Configuração da IA

Na raiz do projeto, crie `.env` a partir do modelo fornecido.

~~~bash
cp -n .env.example .env
~~~

Preencha `OPENAI_API_KEY` no arquivo `.env` com sua chave da API. O modelo padrão é `gpt-4.1-mini`. Para usar outro, defina `OPENAI_MODEL` com um modelo disponível para sua conta que ofereça suporte à Responses API e a chamadas de ferramentas. Variáveis já definidas no ambiente têm precedência sobre o arquivo.

Reinicie o Streamlit e confirme que **Usar agente de IA** está ativo. Use o chat da aba **Auditoria** para solicitar uma análise, por exemplo, “Identifique pagamentos atrasados e possíveis duplicidades”.

## Testes

Com o ambiente virtual ativo, execute na raiz do projeto.

~~~bash
python -m pytest
~~~

A execução em Linux com Python 3.14.10 e pytest 9.2.0 aprovou os **8 testes**. A suíte cobre interpretação monetária, vencimentos, duplicidades, rejeição de planilhas inválidas, exportação e orquestração do agente. Os testes da OpenAI usam um cliente simulado. A demonstração, a execução manual e a disponibilidade do download também foram verificadas com a interface de testes do Streamlit.

## Limitações e melhorias futuras

- A importação usa apenas a primeira aba e exige o layout previsto. Células de valor calculadas por fórmula precisam conter o resultado como valor para entrar nos totais.
- A detecção de duplicidades usa correspondência exata após normalização de fornecedor, nota fiscal e valor. O resultado sinaliza casos para revisão humana.
- O histórico fica na sessão e é reiniciado ao carregar outra planilha. O agente processa cada pergunta de forma independente, sem reaproveitar mensagens anteriores.
- Melhorias possíveis incluem mapeamento de colunas, leitura de múltiplas abas, comparação entre períodos e regras de duplicidade configuráveis.

## Autor

João Guilherme da Silva · [GitHub](https://github.com/joaoguiilhermeJ)

## Licença

[MIT](LICENSE).
