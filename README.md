# Desafio Técnico NEXDOM — Pipeline ETL Medallion (ANS)

Pipeline de dados utilizando **Python** e **DuckDB** seguindo a arquitetura **Medallion** (`bronze`, `silver` e `gold`) para integrar e analisar dados abertos da Agência Nacional de Saúde Suplementar (**ANS**): cadastro de operadoras (ativas e canceladas), operadoras acreditadas, Índice Geral de Reclamações (**IGR**) e Taxa de Resolutividade (**TR**).

---

## Decisão de Arquitetura e Evolução para Produção

- **Adequação ao escopo do desafio:** como o volume de dados da ANS é moderado (não configura cenário de *Big Data*), o projeto tem caráter temporário/avaliativo e o prazo é curto, optou-se por uma stack leve, local e reprodutível com **Python + DuckDB** e exportação analítica para **Power BI** (via projeto `.pbip` e arquivos `.parquet` na camada `gold`), evitando o custo de configurar infraestrutura de servidor ou ferramentas pesadas apenas para o teste.
- **Aderência conceitual ao fluxo de ETL:** embora o ambiente produtivo de referência envolva extração, *staging*/transformação em banco relacional e camada analítica/BI, a separação em camadas (`bronze` → `silver` → `gold`) mantém a mesma lógica de *staging*, padronização e preparação de dados analíticos antes da visualização.
- **Limitações do modelo local e como escalaria em produção:** por ser um banco *embedded* em arquivo local (`warehouse/ans_database.duckdb`), não expõe conexão remota compartilhada por padrão nem entrega dados brutos/banco pesados via repositório — quem executa roda os scripts localmente. Em um ambiente contínuo de produção, o mesmo desenho lógico pode ser conectado a um banco em servidor (como PostgreSQL ou ClickHouse), agendado em orquestrador/rotina automatizada e plugado à camada de BI sem reescrever as regras de negócio.

---

## Método de Leitura do Painel (Padrão "Z")

O layout do painel foi estruturado para acompanhar o fluxo natural de leitura em **"Z"** (da esquerda para a direita no topo, descendo na diagonal para a esquerda e concluindo da esquerda para a direita na base), facilitando a descoberta progressiva dos insights:

1. **Topo esquerdo (Contexto e KPIs principais):** Visão imediata do cenário geral, filtros/competência e indicadores centrais.
2. **Topo direito (Comparativos e rankings):** Contrastes rápidos entre operadoras, portes ou segmentos para identificar os destaques e pontos de atenção.
3. **Meio / diagonal (Relacionamentos e dispersão):** Cruzamento entre indicadores (como IGR, resolutividade, volume e *outliers*) para entender o comportamento por trás dos números.
4. **Base (Detalhamento, evolução ou segmentação):** Aprofundamento temporal, por natureza/modalidade ou detalhamento granular para apoiar a decisão final.

---

## Identidade Visual e Paleta de Cores

A identidade visual do painel e da documentação segue as cores institucionais da logo da ANS, mantendo coerência visual e boa leitura:

- **Azul ANS (`#006F8A`):** Cor principal para destaques, títulos, barras ou indicadores primários.
- **Verde ANS (`#6E9B40`):** Cor secundária para destaques complementares, metas positivas ou séries comparativas.
- **Fundo Claro / Branco (`#E7F2FF` e `#FFFFFF`):** Base clara alinhada ao fundo da logo para manter contraste e limpeza visual.

---

## Como executar o Pipeline

Execute os scripts na ordem das camadas a partir da raiz do repositório:

`python src/etl/01_bronze.py`
`python src/etl/02_silver.py`
`python src/etl/03_gold.py`

> **Configuração do Power BI (`.pbip`):** como a pasta `data/gold/` e os arquivos `.parquet` são gerados localmente e ignorados no Git, ao clonar o repositório e rodar o pipeline, abra o Power BI Desktop, vá em **Transformar dados -> Editar parâmetros** e atualize o parâmetro **`PastaGold`** para o caminho da pasta `data/gold` no seu ambiente (por exemplo, `<caminho_do_repo>/data/gold`). Em seguida, clique em **Fechar e aplicar**.

---

## Camada Gold: Objetos, Granularidade e Observações da Base

- `gold.dim_operadoras_gold`: cadastro consolidado das operadoras (ativas, canceladas e flag de acreditação), com granularidade de 1 linha por operadora (`registro_ans`).

- `gold.fato_igr_gold` (`fato_igr_gold.parquet`): indicadores de reclamações e beneficiários reclamantes por operadora, competência e cobertura/quebra da base IGR. Uma mesma operadora e competência pode ter mais de uma linha quando há mais de uma cobertura (ex.: médico-hospitalar e odontológico).

- `gold.fato_resolutividade_gold` (`fato_resolutividade_gold.parquet`): dados da Taxa de Resolutividade (`vl_tr`, `numerador`, `denominador` e natureza NIP `tp_natureza`) por operadora, competência e natureza. **Limitação histórica da fonte:** a base oficial de Taxa de Resolutividade disponível para o projeto vai apenas até 2019, o que explica a ausência de valores de TR em competências posteriores na série temporal.

- `gold.vw_desempenho_operadoras` (`vw_desempenho_operadoras.parquet`): visão consolidada agregada por (`registro_ans`, `competencia`), reunindo médias/somas de IGR, reclamações, beneficiários reclamantes, TR e atributos cadastrais da operadora para ranking, matriz por porte, outliers e evolução temporal.

---

## Medidas e Regras Analíticas no Power BI

- Agregações corretas: usa-se Média para taxas e índices (igr_medio, tr_media, vl_tr) — evitando somar taxas como volume — e Soma para volumes (total_reclamacoes, total_beneficiarios_reclamantes, qtd_reclamacoes). A contagem distinta de registro_ans na visão consolidada reflete as operadoras presentes nas tabelas de IGR/TR, distinto do cadastro total.

- `Score Desempenho`: medida combinada que **avalia alta resolutividade com baixo índice de reclamações** (AVERAGE(vw_desempenho_operadoras[tr_media]) - (AVERAGE(vw_desempenho_operadoras[igr_medio]) / 100)). Operadoras com carteira muito pequena ou em liquidação/massa falida com IGR elevado podem apresentar scores negativos extremos.

- `Reclamações por 10k`: taxa proporcional calculada como (SUM(total_reclamacoes) / SUM(total_beneficiarios_reclamantes)) * 10000, **expressa o volume de reclamações a cada 10 mil beneficiários reclamantes na base IGR para o recorte filtrado**.

---

## Validação e Testes de Qualidade do ETL

Antes da entrega analítica, foram executadas verificações SQL no DuckDB para assegurar integridade entre camadas, tipagem e relacionamentos. Todas as consultas de auditoria estão centralizadas em `src/tests/validacoes.sql`.

### Como executar os testes
1. Abra o arquivo `src/tests/validacoes.sql` no VS Code com a extensão do DuckDB instalada.
2. Conecte-se ao banco local (`ATTACH 'warehouse/ans_database.duckdb' AS ans;` ou selecione o arquivo `.duckdb` na extensão).
3. Posicione o cursor sobre a consulta desejada (separada por `;`) e pressione `Ctrl + Enter` para executar individualmente.

### Checagens realizadas
- **Contagem ponta a ponta no IGR:** `bronze.igr`, `silver.fato_igr` e `gold.fato_igr_gold` mantiveram exatamente o mesmo número de linhas, sem perda ou explosão na transição entre camadas.
- **Totais numéricos e nulos críticos:** a comparação entre `silver.fato_igr` e `gold.fato_igr_gold` confirmou os mesmos `registro_ans` distintos, reclamações, beneficiários reclamantes, média de IGR e **0** nulos em `registro_ans`.
- **Integridade referencial (`silver` e `gold`):** o cruzamento de `registro_ans` entre os fatos (`fato_resolutividade`, `fato_igr` e `gold.vw_desempenho_operadoras`) e a dimensão de operadoras (`dim_operadoras` / `gold.dim_operadoras_gold`) retornou **0** operadoras órfãs sem correspondência cadastral.
- **Consolidação da visão analítica:** `gold.vw_desempenho_operadoras` totalizou **123.617 linhas** (**1.632 operadoras distintas** com indicadores de IGR e taxa de resolutividade).
- **Normalização de chave (`registro_ans`):** validação via regex (`^\d{6}$`) confirmando 6 dígitos numéricos padronizados, sem espaços ou caracteres inválidos, em `dim_operadoras` e `fato_resolutividade`.
- **Saneamento numérico e temporal:** checagem de faixas válidas de datas (`DATA_REGISTRO_ANS`, `DATA_DESCREDENCIAMENTO`, `DT_ATUALIZACAO`) e ausência de valores negativos ou divisões por zero indevidas (`vl_tr_num`, `nr_numerador_int`, `nr_denominador_int`).
- **Unicidade de grão:** verificação de duplicidade na chave composta (`registro_ans`, `CD_COMPETENCIA`, `TP_NATUREZA`) em `fato_resolutividade` e mapeamento de disponibilidade da coluna de porte entre as fontes no schema `silver`.

## Arquitetura do Projeto

O projeto organiza o processamento em camadas incrementais para separar ingestão bruta, padronização/qualidade e consumo analítico:

- **`bronze`:** ingestão das bases brutas com tratamento de *encoding*, normalização inicial de nomes/estrutura e adição de colunas técnicas de auditoria (`_arquivo_origem` e `_dt_ingestao`).
- **`silver`:** limpeza, tipagem estrita e regras de negócio baseadas nos dicionários oficiais da ANS (incluindo `dicionario_de_dados_das_operadoras_ativas.ods`, `dicionario_de_dados_das_operadoras_canceladas.ods`, `Dicionario_IGR_versao_2023.ods` e `dicionario-pde-048-taxa_de_resolutividade.ods`), com validação de integridade, cobertura de chaves e ausência de duplicidade indevida de grão.
- **`gold`:** modelagem analítica final voltada às perguntas de negócio, às análises obrigatórias do desafio e ao consumo no Power BI, materializada em tabelas/view no DuckDB e exportada em `.parquet` em `data/gold/`.

Estrutura atual do repositório:

```text

├── .github/agents/ 
    └── ans-analyst.agent.md       
├── .vscode/
│   └── settings.json                  # Configurações de ambiente / caminhos relativos
├── bi/
│   ├── ans_monitoramento_operadoras.Report/
│   ├── ans_monitoramento_operadoras.SemanticModel/
│   └── ans_monitoramento_operadoras.pbip
├── data/
│   ├── gold/
│   │   ├── dim_operadoras_gold.parquet
│   │   ├── fato_igr_gold.parquet
│   │   ├── fato_resolutividade_gold.parquet
│   │   └── vw_desempenho_operadoras.parquet
│   └── raw/
│       ├── dicionario_de_dados_das_operadoras_ativas.ods
│       ├── dicionario_de_dados_das_operadoras_canceladas.ods
│       ├── Dicionario_IGR_versao_2023.ods
│       ├── dicionario-pde-048-taxa_de_resolutividade.ods
│       ├── IGR.csv
│       ├── operadoras_acreditadas_2025.csv
│       ├── operadoras_registro_ativo.csv
│       ├── operadoras_registro_cancelado.csv
│       └── taxa_de_resolutividade.csv
├── docs/                              # Imagens, Relatório técnico (documentação) e insights executivos
├── src/
│   └── etl/
│       ├── config.py                  # Caminhos e configurações do banco DuckDB
│       ├── 01_bronze.py               # Ingestão para o schema bronze
│       ├── 02_silver.py               # Limpeza, tipagem e regras para o schema silver
│       └── 03_gold.py                 # Tabelas/visões analíticas e exportações da gold
     └── tests/
        └──validacoes.sql              #Queries de validação de dados
├── tools/                             # Scripts auxiliares / utilitários
├── warehouse/
│   └── ans_database.duckdb            # Banco local DuckDB (gerado/ignorado conforme .gitignore)
├── .gitignore
├── README.md
└── requirements.txt

```

![Painel BI](docs/images/painel.png)


---

## Agente de Análise (`ans-analyst`)

Este repositório inclui um agente customizado definido em `.github/agents/ans-analyst.agent.md` para responder às perguntas do desafio com base nos dados tratados da camada Gold (`data/gold/*.parquet`) e nos dicionários de dados (`data/raw/*.ods`).

### O que o agente faz
* Consulta os dicionários `.ods` em `data/raw/` para interpretar códigos, categorias e métricas.
* Executa scripts/consultas nos arquivos `.parquet` em `data/gold/` (`vw_desempenho_operadoras.parquet`, `dim_operadoras_gold.parquet`, `fato_igr_gold.parquet` e `fato_resolutividade_gold.parquet`) para calcular proporções, filtros e correlações sem estimativas manuais.
* Responde em linguagem natural em português, explicitando os critérios adotados na análise.

### Como utilizar

#### 1. Localmente (VS Code / Copilot)
1. Certifique-se de que os arquivos da camada Gold (`data/gold/*.parquet`) e os dicionários (`data/raw/*.ods`) estão presentes no seu ambiente local, junto com as dependências Python usadas na leitura dos dados (`pandas`, `pyarrow`, `duckdb`, `odfpy`).
2. Abra o painel do Copilot no VS Code, selecione ou mencione o agente `ans-analyst` e envie as perguntas desejadas.

#### 2. No GitHub (Sessões / Fluxos remotos)
1. Garanta que `.github/agents/ans-analyst.agent.md` (e os arquivos de dados que o agente precisará ler na execução remota) estejam commitados e enviados para a branch do repositório.
2. Inicie uma sessão ou delegue uma tarefa/issue ao agente no GitHub e acompanhe o andamento na aba **Agents** (**Sessions**).