# Sistema Integrado de Engenharia de Dados

Projeto prático da disciplina **Engenharia de Dados** (Prof. André Britto de Carvalho) em **Python**, **TypeScript**, **SQL** e **Apache Hop**, integrando bancos relacionais (**PostgreSQL / AWS RDS**), banco orientado a documentos (**MongoDB**), dados abertos da **UFS (2020–2026)**, pipelines **ETL** em Esquema Estrela, API **FastAPI** e interface web **React + Vite**.

---

## Arquitetura e Estrutura do Projeto

```text
university-dw-pipeline/
├── .env.example                                  # Modelo de variáveis de ambiente
├── requirements.txt                              # Dependências Python (FastAPI, Uvicorn, SQLAlchemy, PyMongo, etc.)
├── docs/
│   ├── ARQUITETURA.md                            # Documento de arquitetura do sistema
│   ├── MAPEAMENTO_NOSQL.md                       # Mapeamento das 16 tabelas -> coleções MongoDB e restrições
│   ├── PESQUISA_NOSQL.md                         # Pesquisa de SGBDs NoSQL e critérios de modelagem
│   ├── evidencias/                               # Saídas geradas por scripts/demo_crud_mongo.py
│   └── Trabalho_Prtico_de_Engenharia_de_Dados-1.pdf
├── schemas/
│   └── universidade.sql                          # Script SQL original de referência
├── sql/
│   ├── 01_schema_relacional.sql                  # DDL do schema universidade + carga inicial (Parte 1)
│   ├── 02_esquema_estrela.sql                    # DDL do schema dw (Esquema Estrela da Parte 3)
│   └── 03_usuario_etl.sql                        # Criação da role etl_user e permissões de leitura/carga no DW
├── scripts/
│   ├── setup_postgres.py                         # Inicialização dos bancos e schema relacional no RDS
│   ├── carregar_script_mongo.py                  # Carga idempotente de schemas/universidade.sql nas 16 coleções
│   ├── demo_crud_mongo.py                        # Demonstração do CRUD NoSQL e restrições com saída em docs/evidencias/
│   └── download_ufs_data.py                      # Download dos CSVs abertos da UFS (dados.ufs.br) para hop/dados/
├── hop/
│   ├── README.md                                 # Setup do Apache Hop 2.20 + plugin MongoDB e guia de execução
│   ├── project-config.json                       # Configuração do projeto Hop (variável DIR_DADOS_UFS)
│   ├── wf_carga_dw.hwf                           # Workflow principal (membros sk=0 -> 4 dimensões -> fato_turma)
│   ├── pipelines/
│   │   ├── p_dim_departamento.hpl                # Carga de dw.dim_departamento (Postgres + MongoDB + UFS)
│   │   ├── p_dim_disciplina.hpl                  # Carga de dw.dim_disciplina (componentes de graduação)
│   │   ├── p_dim_professor.hpl                   # Carga de dw.dim_professor (docentes + nomes de turmas)
│   │   ├── p_dim_semestre.hpl                    # Carga de dw.dim_semestre (ano, periodo, rotulo_semestre)
│   │   └── p_fato_turma.hpl                      # Carga de dw.fato_turma (métricas e lookup de surrogate keys)
│   ├── metadata/                                 # Conexões (pg_operacional, pg_dw, mongo_nosql) e run configs
│   ├── environments/
│   │   └── exemplo-config.json                   # Modelo de variáveis de ambiente do Hop (sem credenciais)
│   └── dados/
│       ├── README.md                             # Documentação dos CSVs da UFS e decisões de mapeamento
│       ├── unidades_academicas.csv               # Unidades acadêmicas da UFS
│       ├── componentes_curriculares.csv          # Componentes curriculares da UFS
│       ├── docentes.csv                          # Docentes ativos da UFS
│       └── turmas_2020.csv ... turmas_2026.csv   # Turmas ofertadas na UFS de 2020 a 2026
├── src/
│   ├── api/
│   │   ├── main.py                               # Aplicação FastAPI (/api/health, CORS, static dist)
│   │   ├── dependencies.py                       # AppRuntime (conexões e serviços em tempo real)
│   │   ├── errors.py                             # Tradução de erros SQL/NoSQL para payloads amigáveis
│   │   └── routers/
│   │       ├── sql_crud.py                       # Rotas REST da Parte 1 (/api/sql/*)
│   │       ├── nosql_crud.py                     # Rotas REST da Parte 2 (/api/nosql/*)
│   │       └── dw_analytics.py                   # Rotas REST da Parte 3 (/api/dw/*)
│   ├── domain/
│   │   ├── models_sql.py                         # Modelos Pydantic da Parte 1
│   │   ├── models_nosql.py                       # Modelos Pydantic das 4 coleções do CRUD (MongoDB)
│   │   └── models_nosql_catalog.py               # Modelos Pydantic das 12 coleções restantes
│   ├── infrastructure/
│   │   ├── config.py                             # Leitura de .env e construção segura de URLs
│   │   ├── postgres_connection.py                # Conexão PostgreSQL (AWS RDS) + fallback SQLite
│   │   ├── mongo_connection.py                   # Conexão MongoDB + fallback em memória
│   │   └── mongo_mock.py                         # Mock in-memory compatível com PyMongo
│   ├── repositories/
│   │   ├── nosql/
│   │   │   ├── mongo_schema_validators.py        # Validadores $jsonSchema e índices únicos (16 coleções)
│   │   │   ├── catalog_schemas.py                # $jsonSchema e índices das 12 coleções do catálogo
│   │   │   ├── foreign_keys.py                   # Registro das FKs e regras de ON DELETE
│   │   │   └── repositories.py                   # Repositórios PyMongo (usuarios, cursos, estudantes, vinculos)
│   │   └── sql/
│   │       ├── base.py                           # BaseSQLRepository (queries parametrizadas + RETURNING)
│   │       ├── usuario_repository.py             # CRUD para universidade.usuario
│   │       ├── professor_repository.py             # CRUD para universidade.professor
│   │       ├── turma_repository.py               # CRUD para universidade.turma
│   │       └── leciona_repository.py             # CRUD para universidade.leciona
│   └── services/
│       ├── sql_service.py                        # Orquestração, validações cruzadas e transações SQL
│       ├── nosql_service.py                      # Integridade referencial, RESTRICT e domínio no MongoDB
│       ├── nosql_catalog_service.py              # CRUD com restrições das 12 coleções do catálogo
│       ├── nosql_integrity.py                    # FOREIGN KEY e ON DELETE (RESTRICT/CASCADE/SET NULL)
│       ├── nosql_errors.py                       # Exceções compartilhadas da camada NoSQL
│       ├── sql_script_parser.py                  # Leitura dos INSERT/UPDATE do script universidade
│       ├── script_loader.py                      # Carga do script original nas 16 coleções
│       └── dw_analytics_service.py               # Consultas analíticas ao Esquema Estrela (PostgreSQL DW)
├── frontend/
│   ├── package.json                              # React 18, TypeScript, Vite, Recharts, Lucide
│   ├── vite.config.ts                            # Proxy /api -> http://127.0.0.1:8000
│   └── src/
│       ├── App.tsx                               # Orquestração das 3 abas e polling de conexões (/api/health)
│       ├── services/                             # Clientes tipados (api.ts, crudApi.ts, dwApi.ts)
│       └── components/
│           ├── Layout.tsx                        # Cabeçalho responsivo e navegação entre Partes 1, 2 e 3
│           ├── ConnectionStatusBar.tsx           # Status em tempo real (AWS vs. Fallback Local + latência)
│           ├── AlertBanner.tsx                   # Alertas visuais amigáveis de integridade e domínio
│           ├── OperationLogCard.tsx              # Histórico imediato pós-operação para demonstração
│           ├── RelationalCrudView.tsx            # CRUD completo da Parte 1 + criação atômica turma/leciona
│           ├── NoSqlCrudView.tsx                 # CRUD completo da Parte 2 + carga/limpeza e simulação de restrições
│           └── AnalyticsDwView.tsx               # Dashboard DW (gráficos por semestre/departamento, KPIs e filtros)
└── tests/
    ├── test_infrastructure.py                    # Infraestrutura: Config, PostgresConnection e MongoConnection (8 testes)
    ├── test_sql_models_and_repositories.py       # Modelos Pydantic e repositórios SQL com RETURNING (8 testes)
    ├── test_sql_service.py                       # SQLService, integridade e rollback atômico (4 testes)
    ├── test_nosql_service.py                     # NoSQLService, integridade cruzada e RESTRICT (2 testes)
    ├── test_nosql_catalog.py                     # Restrições das 16 coleções e aderência ao mapeamento (16 testes)
    ├── test_script_loader.py                     # Parser SQL e carga idempotente nas 16 coleções (13 testes)
    ├── test_api_health.py                        # Endpoints /api/health e /api/health/reconnect (2 testes)
    ├── test_api_crud.py                          # API REST das Partes 1 e 2 e respostas de erro estruturadas (2 testes)
    └── test_dw_analytics.py                      # Agregações do DW, filtros e tratamento de turmas sem nota (3 testes)
```

---

## O que foi Implementado

### 1. Infraestrutura e Banco Relacional
- **`Config` (`src/infrastructure/config.py`)**: carrega variáveis do `.env` (`POSTGRES_*`, `MONGO_*`, `USE_LOCAL_FALLBACK`, `DB_CONNECT_TIMEOUT`), constrói URLs SQLAlchemy escapando credenciais e mascara segredos via `safe_summary()`.
- **`PostgresConnection` (`src/infrastructure/postgres_connection.py`)**: gerencia `Engine` e sessões transacionais (`get_session()`) para o banco operacional (`for_operacional()`) e DW (`for_dw()`), com `test_connection()` (`SELECT 1`) e fallback automático para SQLite (com `PRAGMA foreign_keys=ON`) quando `USE_LOCAL_FALLBACK=True` ou em falha de conexão.
- **`MongoConnection` / `InMemoryMongoClient` (`src/infrastructure/mongo_connection.py`, `mongo_mock.py`)**: gerenciador de conexão PyMongo com fallback em memória compatível com índices únicos, `$jsonSchema` e operadores de consulta.
- **Schema e Setup (`sql/01_schema_relacional.sql`, `scripts/setup_postgres.py`)**: cria os databases no RDS, aplica o schema `universidade`, domínios (`matricula`, `tipo_cpf`), tipos enumerados (`tipo_jornada`, `tipo_formacao`, etc.), tabelas, carga inicial de dados e sincronização de sequences.

### 2. Parte 1 — CRUD Relacional
Cobertura completa das 4 entidades definidas no trabalho: **`usuario`**, **`professor`**, **`turma`** e **`leciona`**.
- **Domínio (`src/domain/models_sql.py`)**: schemas `Create`, `Update` parcial e leitura para `Usuario`, `Professor`, `Turma` e `Leciona`, com `TipoFormacao`, `TipoJornada`, normalização de `cpf` e campos multivalorados.
- **Repositórios (`src/repositories/sql/`)**: `BaseSQLRepository` com queries parametrizadas e cláusula `RETURNING`.
- **Serviço (`src/services/sql_service.py`)**: validação de referências, exceções de domínio (`EntityNotFoundError`, `SQLIntegrityError`) e operações compostas atômicas (`criar_professor_com_usuario`, `criar_turma_com_professor`).

### 3. Parte 2 — Modelagem e CRUD NoSQL com Restrições Relacionais
Mapeia as **16 tabelas** do script `universidade` para **16 coleções** do MongoDB (decisões e tabelas completas em [docs/MAPEAMENTO_NOSQL.md](docs/MAPEAMENTO_NOSQL.md); pesquisa de SGBDs em [docs/PESQUISA_NOSQL.md](docs/PESQUISA_NOSQL.md)). Usa a estratégia em **3 camadas de defesa** de [docs/ARQUITETURA.md](docs/ARQUITETURA.md). O CRUD (API e interface) cobre `usuarios`, `estudantes`, `cursos` e `vinculos`; as outras 12 coleções (`departamentos`, `professores`, `disciplinas`, `semestres`, `turmas`, `leciona`, `cursa`, `projetos`, `planos`, `salas`, `horarios`, `alocacoes`) seguem as mesmas restrições e são consumidas pelo ETL da Parte 3.
- **Domínio (`src/domain/models_nosql.py`, `models_nosql_catalog.py`)**: valida `NOT NULL`, formatos de CPF, `mc` entre `0.0` e `10.0`, faixas de `CHECK` (créditos, orçamento, nota) e domínios enumerados (`StatusVinculo`: `Ativo`, `Cancelada`, `Formando`, `Graduado`; `formacao`, `tipo_jornada_trabalho`, `grau`, `turno`, `nivel`), além de validação temporal.
- **Banco (`mongo_schema_validators.py`, `catalog_schemas.py`)**: `$jsonSchema` e índices únicos para PK e `UNIQUE` de todas as coleções (usando `partialFilterExpression` quando a coluna é anulável, para preservar a semântica `SQL UNIQUE` com `NULL`, e `sparse` em `usuarios.login`).
- **Serviço (`nosql_service.py`, `nosql_catalog_service.py`, `nosql_integrity.py`)**: valida FKs na gravação e aplica `ON DELETE` (`RESTRICT`, `CASCADE`, `SET NULL`) segundo o registro [foreign_keys.py](src/repositories/nosql/foreign_keys.py). A remoção é planejada antes de executar: se algum `RESTRICT` for violado, nada é alterado.
- **Carga do script original e limpeza**: `python scripts/carregar_script_mongo.py` grava as linhas de `schemas/universidade.sql` nas 16 coleções de forma idempotente passando pelas 3 camadas. Na interface e API, `POST /api/nosql/seed` ("Carregar script original") e `POST /api/nosql/limpar` ("Apagar dados do MongoDB", com confirmação em dois cliques preservando validadores e índices) permitem demonstrar a carga e reset completo. `GET /api/nosql/colecoes` e `GET /api/nosql/colecoes/{name}` expõem contagens e documentos das coleções.
- **Evidência do CRUD**: `python scripts/demo_crud_mongo.py` executa criar, ler, atualizar e remover nas 4 coleções, exibe documento e contagem antes e depois direto do MongoDB e valida a recusa de operações inválidas, salvando o relatório em `docs/evidencias/` (recusa rodar no fallback em memória, salvo se `--allow-fallback` for passado apenas para ensaio).

### 4. Parte 3 — Data Warehouse (Esquema Estrela), Dados Abertos da UFS e ETL no Apache Hop
- **Modelagem Dimensional (`sql/02_esquema_estrela.sql`, `sql/03_usuario_etl.sql`)**: cria o schema `dw` no banco `universidade_dw` com as 4 dimensões (`dim_departamento`, `dim_disciplina`, `dim_professor`, `dim_semestre`), a tabela fato `fato_turma` (grão: turma × professor por semestre, com `fonte_origem IN ('POSTGRES', 'MONGODB', 'UFS')`, chaves substitutas `GENERATED BY DEFAULT AS IDENTITY`, chaves naturais `UNIQUE` e índices OLAP) e as permissões do usuário `etl_user` (carga) e `professor` (leitura para a API).
- **Dados Abertos da UFS (`scripts/download_ufs_data.py`, `hop/dados/`)**: os arquivos CSV de `dados.ufs.br` (`unidades_academicas.csv`, `componentes_curriculares.csv`, `docentes.csv` e `turmas_2020.csv` … `turmas_2026.csv`) ficam versionados em `hop/dados/` exatamente como entregues pelo portal; o script permite baixá-los novamente. Detalhes de layout e mapeamento estão em [hop/dados/README.md](hop/dados/README.md).
- **Pipelines e Workflow Apache Hop (`hop/wf_carga_dw.hwf`, `hop/pipelines/*.hpl`)**:
  - `wf_carga_dw.hwf` garante os registros `NÃO INFORMADO` (`sk = 0`), executa as dimensões (`p_dim_departamento` → `p_dim_disciplina` → `p_dim_professor` → `p_dim_semestre`) e, por último, carrega `p_fato_turma`.
  - Integra PostgreSQL operacional (Parte 1), MongoDB (Parte 2) e CSVs da UFS (2020–2026), filtrando componentes de graduação (`nivel = 'G'`), descartando turmas `EXCLUIDA`/`CANCELADA`, padronizando códigos de turma (`TURMA 01`), desduplicando linhas presentes tanto no Postgres quanto no MongoDB e aplicando carga incremental/idempotente em lote (`Merge rows (diff)` + `Synchronize after merge`).
  - Guia completo de instalação do Apache Hop 2.20 + plugin MongoDB e execução em [hop/README.md](hop/README.md).

### 5. Interface Web (React + TypeScript + Vite) e API FastAPI
- **Navegação & Status em Tempo Real**: abas responsivas para **CRUD Relacional**, **CRUD NoSQL** e **Analytics DW**, com barra superior exibindo status ao vivo dos 3 bancos (`PostgreSQL Operacional`, `MongoDB NoSQL` e `PostgreSQL DW`), latência em ms, indicação de modo (`PostgreSQL AWS RDS` / `MongoDB Remoto` vs. `Fallback Local`) e botão de reconexão manual (`/api/health/reconnect`).
- **CRUD Interativo + Feedback Imediato**: formulários de criação e edição, atualização automática das tabelas pós-operação com destaque visual na linha afetada, histórico das últimas operações executadas e alertas visuais diferenciados para violações de integridade referencial, chave única e domínio no PostgreSQL e MongoDB (incluindo botões de simulação rápida de restrições na aba NoSQL).
- **Dashboard Analytics DW (`src/services/dw_analytics_service.py`, `frontend/src/components/AnalyticsDwView.tsx`)**:
  - Detecta automaticamente o schema do DW e consulta métricas reais de `fato_turma` e das 4 dimensões (sem exibir dados sintéticos caso a tabela ainda esteja vazia).
  - KPIs consolidados (turmas analisadas, discentes matriculados, taxa de aprovação/reprovação calculada sobre discentes com nota e média geral ponderada).
  - Gráficos interativos (Recharts): **Matriculados e Taxa de Aprovação por Semestre** (barras de volume de todas as fontes + linha de aprovação onde há nota), **Turmas e Média de Notas por Semestre** e **Desempenho Consolidado por Departamento**.
  - Filtros dinâmicos por **Departamento**, **Disciplina**, **Intervalo de Anos** (todos os anos presentes no DW, incluindo os do script original e 2020–2026) e **Fonte Origem (ETL)**, além da tabela detalhada de `fato_turma`.

---

## Configuração e Execução

### 1. Ambiente Virtual e Dependências (Python + Node.js/npm)
```bash
# Linux / macOS
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Windows (PowerShell)
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt

# Opcional: instalar Node.js e npm isolados dentro do venv (caso não estejam no sistema)
pip install nodeenv
nodeenv -p --prebuilt
```

### 2. Variáveis de Ambiente
Copie o arquivo de exemplo e preencha suas credenciais:
```bash
cp .env.example .env
```

Principais variáveis em `.env`:
- `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB_OPERACIONAL`, `POSTGRES_DB_DW`
- `MONGO_URI`, `MONGO_DB_NAME`
- `USE_LOCAL_FALLBACK` (`False` para conectar na AWS; `True` para modo local SQLite/Mock)
- `DB_CONNECT_TIMEOUT` (opcional; timeout de conexão em segundos, padrão `5`)

### 3. Aplicar os Schemas no PostgreSQL (AWS RDS)
1. Crie os bancos (`universidade` e `universidade_dw`) e aplique o schema operacional da Parte 1 (`sql/01_schema_relacional.sql`):
   ```bash
   python scripts/setup_postgres.py
   ```
2. No banco `universidade_dw` (como administrador), aplique o Esquema Estrela e crie a role de ETL (`sql/02_esquema_estrela.sql` seguido de `sql/03_usuario_etl.sql` — ajustando a senha do `etl_user` antes ou via `\password etl_user` no `psql`).

### 4. Popular e Validar o MongoDB (Parte 2)
Com o `.env` apontando para o MongoDB:
```bash
# Carga idempotente das 16 coleções a partir de schemas/universidade.sql
python scripts/carregar_script_mongo.py

# Roteiro demonstrativo de CRUD + restrições na AWS (grava evidência em docs/evidencias/)
python scripts/demo_crud_mongo.py
```
> Também é possível carregar e apagar os dados das 16 coleções diretamente pela aba **CRUD NoSQL** na interface web.

### 5. Executar o ETL no Apache Hop (Parte 3)
1. Os CSVs da UFS já estão em `hop/dados/`. Para atualizar os arquivos diretamente do portal `dados.ufs.br`:
   ```bash
   python scripts/download_ufs_data.py
   ```
2. Siga [hop/README.md](hop/README.md) para configurar o Apache Hop 2.20 (com o plugin do MongoDB), criar `hop/environments/rds-config.json` a partir de `hop/environments/exemplo-config.json` e executar `hop/wf_carga_dw.hwf` (via Hop GUI ou `hop-run.bat`).

### 6. Compilar o Frontend e Executar a Aplicação
```bash
cd frontend
npm install
npm run build
cd ..
```

- **Modo Desenvolvimento (dois terminais, com hot-reload):**
  ```bash
  # Terminal 1 — API FastAPI
  uvicorn src.api.main:app --reload --port 8000

  # Terminal 2 — Frontend Vite (proxy /api -> :8000)
  cd frontend && npm run dev
  ```
- **Modo Unificado (após `npm run build`):**
  ```bash
  uvicorn src.api.main:app --port 8000
  ```
  Acesse `http://127.0.0.1:8000`.

### 7. Executar os Testes
Execute a suíte completa de testes unitários e de integração da API:
```bash
python -m unittest discover -s tests -v
```
Cobertura atual (**58 testes**):
- `tests/test_infrastructure.py`: `Config`, `PostgresConnection` e `MongoConnection` (8 testes).
- `tests/test_sql_models_and_repositories.py`: modelos Pydantic e CRUD SQL com `RETURNING` (8 testes).
- `tests/test_sql_service.py`: ciclo CRUD completo no `SQLService`, integridade e rollback atômico (4 testes).
- `tests/test_nosql_service.py`: `NoSQLService`, integridade referencial cruzada, `ON DELETE RESTRICT` e domínio (2 testes).
- `tests/test_nosql_catalog.py`: restrições das 16 coleções (chave, `NOT NULL`, domínio, FK, `ON DELETE`, `$jsonSchema`) e aderência a `docs/MAPEAMENTO_NOSQL.md` (16 testes).
- `tests/test_script_loader.py`: parser do script SQL e carga idempotente das linhas originais nas 16 coleções (13 testes).
- `tests/test_api_health.py`: endpoints `/api/health` e `/api/health/reconnect` (2 testes).
- `tests/test_api_crud.py`: endpoints REST das Partes 1 e 2 e respostas de erro estruturadas (2 testes).
- `tests/test_dw_analytics.py`: agregações do DW, filtros por departamento/disciplina, tratamento de turmas sem nota e estado vazio pré-Hop (3 testes).

---

## Tecnologias Utilizadas
- **Backend:** Python 3, FastAPI, Uvicorn, SQLAlchemy (`>= 2.0.0`), psycopg2-binary (`>= 2.9.9`), PyMongo (`>= 4.6.0`), Pydantic (`>= 2.5.0`), python-dotenv (`>= 1.0.0`), pandas (`>= 2.1.0`), httpx (`>= 0.27.0`).
- **Frontend:** React 18, TypeScript, Vite, Recharts, Lucide React.
- **ETL & Dados:** Apache Hop 2.20 (Java 21 + plugin MongoDB), Dados Abertos da UFS (`dados.ufs.br`).
- **Bancos de Dados:** PostgreSQL (AWS RDS — Operacional `universidade` e DW Esquema Estrela `universidade_dw`), MongoDB (NoSQL `universidade_nosql`), SQLite & `InMemoryMongoClient` (fallback local).
