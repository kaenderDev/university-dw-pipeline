# Sistema Integrado de Engenharia de Dados

Projeto prático da disciplina **Engenharia de Dados** (Prof. André Britto de Carvalho) em **Python** e **TypeScript**, estruturado em arquitetura em camadas com **FastAPI**, **React + Vite**, **PostgreSQL (AWS RDS)**, **MongoDB**, **Pydantic**, **SQLAlchemy** e **unittest**.

> **Nota de estado do repositório:** Este `README.md` documenta o estado atual consolidado até a branch `frontend` (Infraestrutura + Parte 1 SQL + Parte 2 NoSQL + API FastAPI + Interface Web React/TypeScript + Dashboard Analytics DW da Parte 3). Os pipelines/workflows do **Apache Hop** (`.hwf` / `.hpl`) que populam o PostgreSQL DW são executados externamente contra o banco DW consultado pelo dashboard.

---

## Status de Implementação

| Módulo / Fase | Status | Branch de Origem |
| :--- | :---: | :--- |
| Infraestrutura (`Config`, `PostgresConnection`, `MongoConnection`, fallback local) | Concluído | `develop` |
| Schema relacional (`01_schema_relacional.sql`) e script de setup no RDS | Concluído | `develop` |
| **Parte 1:** Modelos Pydantic (`models_sql.py`), Repositórios SQL (`RETURNING`), `SQLService` e testes `unittest` | Concluído | `feat/models-sql-repositories` |
| **Parte 2:** Modelagem e CRUD NoSQL (`models_nosql.py`, `$jsonSchema`, índices únicos, `NoSQLService`) | Concluído | `frontend` |
| **Frontend + API:** Backend FastAPI + UI React/TypeScript/Vite com abas, status em tempo real e alertas de integridade/domínio | Concluído | `frontend` |
| **Parte 3 (Analytics DW):** Serviço e Dashboard de gráficos (`fato_turma` + dimensões, 2020–2026, filtros) | Concluído | `frontend` |
| **Parte 3 (ETL):** Pipelines e workflows no Apache Hop (`wf_carga_dw.hwf`) | Externo / Pendente | — |

---

## Arquitetura e Estrutura do Projeto

```text
AtvEngenhariaDados/
├── .env.example                                  # Modelo de variáveis de ambiente
├── requirements.txt                              # Dependências Python (inclui FastAPI, Uvicorn, httpx)
├── docs/
│   ├── ARQUITETURA.md                            # Documento de arquitetura do projeto
│   └── Trabalho_Prtico_de_Engenharia_de_Dados-1.pdf
├── schemas/
│   └── universidade.sql                          # Script SQL original de referência
├── sql/
│   └── 01_schema_relacional.sql                  # DDL do schema universidade + carga inicial
├── scripts/
│   └── setup_postgres.py                         # Inicialização dos bancos e schema no RDS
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
│   │   └── models_nosql.py                       # Modelos Pydantic da Parte 2 (MongoDB)
│   ├── infrastructure/
│   │   ├── config.py                             # Leitura de .env e construção de URLs
│   │   ├── postgres_connection.py                # Conexão PostgreSQL (AWS RDS) + fallback SQLite
│   │   ├── mongo_connection.py                   # Conexão MongoDB + fallback em memória
│   │   └── mongo_mock.py                         # Mock in-memory compatível com PyMongo
│   ├── repositories/
│   │   ├── nosql/
│   │   │   ├── mongo_schema_validators.py        # Validadores $jsonSchema e índices únicos
│   │   │   └── repositories.py                   # Repositórios PyMongo (usuarios, cursos, estudantes, vinculos)
│   │   └── sql/
│   │       ├── base.py                           # BaseSQLRepository (queries parametrizadas + RETURNING)
│   │       ├── usuario_repository.py             # CRUD para universidade.usuario
│   │       ├── professor_repository.py           # CRUD para universidade.professor
│   │       ├── turma_repository.py               # CRUD para universidade.turma
│   │       └── leciona_repository.py             # CRUD para universidade.leciona
│   └── services/
│       ├── sql_service.py                        # Orquestração, validações cruzadas e transações SQL
│       ├── nosql_service.py                      # Integridade referencial, RESTRICT e domínio no MongoDB
│       └── dw_analytics_service.py               # Consultas analíticas ao Esquema Estrela (PostgreSQL DW)
├── frontend/
│   ├── package.json                              # React 18, TypeScript, Vite, Recharts, Lucide
│   ├── vite.config.ts                            # Proxy /api -> http://127.0.0.1:8000
│   └── src/
│       ├── App.tsx                               # Orquestração das 3 abas e polling de conexões
│       ├── services/                             # Clientes tipados (api.ts, crudApi.ts, dwApi.ts)
│       └── components/
│           ├── Layout.tsx                        # Cabeçalho responsivo e navegação entre Partes 1, 2 e 3
│           ├── ConnectionStatusBar.tsx           # Status em tempo real (AWS vs. Fallback Local + latência)
│           ├── AlertBanner.tsx                   # Alertas visuais amigáveis de integridade e domínio
│           ├── OperationLogCard.tsx              # Histórico imediato pós-operação para demonstração
│           ├── RelationalCrudView.tsx            # CRUD completo da Parte 1 + criação atômica turma/leciona
│           ├── NoSqlCrudView.tsx                 # CRUD completo da Parte 2 + simulação de restrições
│           └── AnalyticsDwView.tsx               # Dashboard DW (gráficos 2020–2026 e filtros)
└── tests/
    ├── test_infrastructure.py                    # Testes da camada de infraestrutura (8 testes)
    ├── test_sql_models_and_repositories.py       # Testes dos modelos Pydantic e repositórios SQL (8 testes)
    ├── test_sql_service.py                       # Testes do SQLService e ciclo completo de CRUD (4 testes)
    ├── test_nosql_service.py                     # Testes do NoSQLService e restrições relacionais (2 testes)
    ├── test_api_health.py                        # Testes dos endpoints /api/health e reconnect (2 testes)
    ├── test_api_crud.py                          # Testes end-to-end da API SQL e NoSQL (2 testes)
    └── test_dw_analytics.py                      # Testes do serviço e rotas analíticas do DW (2 testes)
```

---

## O que foi Implementado

### 1. Infraestrutura e Banco Relacional (`develop`)
- **`Config` (`src/infrastructure/config.py`)**: carrega variáveis do `.env` (`POSTGRES_*`, `MONGO_*`, `USE_LOCAL_FALLBACK`, `DB_CONNECT_TIMEOUT`), constrói URLs SQLAlchemy escapando credenciais e mascara segredos via `safe_summary()`.
- **`PostgresConnection` (`src/infrastructure/postgres_connection.py`)**: gerencia `Engine` e sessões transacionais (`get_session()`) para o banco operacional (`for_operacional()`) e DW (`for_dw()`), com `test_connection()` (`SELECT 1`) e fallback automático para SQLite (com `PRAGMA foreign_keys=ON`) quando `USE_LOCAL_FALLBACK=True` ou em falha de conexão.
- **`MongoConnection` / `InMemoryMongoClient` (`src/infrastructure/mongo_connection.py`, `mongo_mock.py`)**: gerenciador de conexão PyMongo com fallback em memória compatível com índices únicos e operadores de consulta.
- **Schema e Setup (`sql/01_schema_relacional.sql`, `scripts/setup_postgres.py`)**: cria o schema `universidade`, domínios (`matricula`, `tipo_cpf`), tipos enumerados (`tipo_jornada`, `tipo_formacao`, etc.), tabelas, carga inicial de dados e sincronização de sequences.

### 2. Parte 1 — CRUD Relacional (`feat/models-sql-repositories`)
Cobertura completa das 4 entidades definidas no trabalho: **`usuario`**, **`professor`**, **`turma`** e **`leciona`**.
- **Domínio (`src/domain/models_sql.py`)**: schemas `Create`, `Update` parcial e leitura para `Usuario`, `Professor`, `Turma` e `Leciona`, com `TipoFormacao`, `TipoJornada`, normalização de `cpf` e campos multivalorados.
- **Repositórios (`src/repositories/sql/`)**: `BaseSQLRepository` com queries parametrizadas e cláusula `RETURNING`.
- **Serviço (`src/services/sql_service.py`)**: validação de referências, exceções de domínio (`EntityNotFoundError`, `SQLIntegrityError`) e operações compostas atômicas (`criar_professor_com_usuario`, `criar_turma_com_professor`).

### 3. Parte 2 — CRUD NoSQL com Restrições Relacionais (`frontend`)
Implementa a estratégia em **3 camadas de defesa** documentada em [ARQUITETURA.md](docs/ARQUITETURA.md) para as coleções `usuarios`, `estudantes`, `cursos` e `vinculos`:
- **Domínio (`src/domain/models_nosql.py`)**: valida `Not Null`, formatos de CPF, `mc` entre `0.0` e `10.0`, `ano_ingresso` e domínios enumerados (`StatusVinculo`: `Ativo`, `Trancado`, `Formado`, `Evadido`; `grau`, `turno`, `nivel`), além de validação temporal (`data_saida >= data_entrada`).
- **Banco (`src/repositories/nosql/mongo_schema_validators.py`)**: aplica `$jsonSchema` no MongoDB real e índices únicos (`uq_usuario_cpf`, `uq_usuario_login`, `uq_curso_codigo`, `uq_estudante_matricula`, `uq_estudante_usuario_cpf`, `uq_vinculo_id`, `uq_vinculo_estudante_curso`).
- **Serviço (`src/services/nosql_service.py`)**: valida FKs cruzadas (`estudante -> usuario`, `vinculo -> estudante/curso`) e bloqueia exclusões com dependentes (`ON DELETE RESTRICT`), lançando `NoSQLIntegrityError` e `NoSQLDomainError` com contexto detalhado.

### 4. Interface Web (React + TypeScript + Vite) e API FastAPI (`frontend`)
- **Navegação & Status em Tempo Real**: abas responsivas para **CRUD Relacional**, **CRUD NoSQL** e **Analytics DW**, com barra superior exibindo status ao vivo dos 3 bancos (`PostgreSQL Operacional`, `MongoDB NoSQL` e `PostgreSQL DW`), latência em ms, indicação de modo (`AWS/Remoto` vs. `Fallback Local`) e botão de reconexão manual.
- **CRUD Interativo + Feedback Imediato**: formulários de criação e edição, atualização automática das tabelas pós-operação com destaque visual na linha afetada, histórico das últimas operações executadas e alertas visuais diferenciados para violações de integridade referencial, chave única e domínio no PostgreSQL e MongoDB (incluindo botões de simulação rápida de restrições na aba NoSQL).

### 5. Parte 3 — Dashboard Analytics DW (`frontend`)
- **Backend (`src/services/dw_analytics_service.py`, `src/api/routers/dw_analytics.py`)**: conecta ao PostgreSQL DW (`PostgresConnection.for_dw()`), detecta o schema de `fato_turma` e das 4 dimensões (`dim_semestre`, `dim_departamento`, `dim_disciplina`, `dim_professor`) e agrega métricas reais carregadas pelo Apache Hop. Caso `fato_turma` ainda esteja vazia, informa explicitamente que aguarda a carga ETL sem exibir dados sintéticos.
- **Visualizações (`frontend/src/components/AnalyticsDwView.tsx`)**:
  - KPIs consolidados (total de turmas, discentes matriculados, taxa de aprovação/reprovação e média geral ponderada).
  - Gráficos interativos (Recharts) de **Taxa de Aprovação vs. Reprovação por Semestre (2020–2026)**, **Média de Notas por Semestre (2020–2026)** e **Desempenho por Departamento**.
  - Filtros dinâmicos por **Departamento**, **Disciplina**, **Intervalo de Anos (2020–2026)** e **Fonte de Origem ETL**, além da tabela detalhada de `fato_turma`.

---

## Configuração e Execução

### 1. Ambiente Virtual e Dependências (Python + Node.js/npm)
```bash
python3 -m venv venv
source venv/bin/activate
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

### 3. Aplicar o Schema Relacional no PostgreSQL (AWS RDS)
```bash
python scripts/setup_postgres.py
```

### 4. Instalar Dependências e Compilar o Frontend
```bash
source venv/bin/activate
cd frontend
npm install
npm run build
cd ..
```

### 5. Executar a Aplicação (Backend + Frontend)
- **Modo Desenvolvimento (dois terminais, com hot-reload):**
  ```bash
  # Terminal 1 — API FastAPI
  source venv/bin/activate
  uvicorn src.api.main:app --reload --port 8000

  # Terminal 2 — Frontend Vite (proxy /api -> :8000)
  source venv/bin/activate
  cd frontend && npm run dev
  ```
- **Modo Unificado (após `npm run build`):**
  ```bash
  source venv/bin/activate
  uvicorn src.api.main:app --port 8000
  ```
  Acesse `http://127.0.0.1:8000`.

### 6. Executar os Testes
Execute a suíte completa de testes unitários e de integração da API:
```bash
source venv/bin/activate
python -m unittest discover -s tests -v
```
Cobertura atual (**28 testes**):
- `tests/test_infrastructure.py`: `Config`, `PostgresConnection` e `MongoConnection` (8 testes).
- `tests/test_sql_models_and_repositories.py`: modelos Pydantic e CRUD SQL com `RETURNING` (8 testes).
- `tests/test_sql_service.py`: ciclo CRUD completo no `SQLService`, integridade e rollback atômico (4 testes).
- `tests/test_nosql_service.py`: `NoSQLService`, integridade referencial cruzada, `ON DELETE RESTRICT` e domínio (2 testes).
- `tests/test_api_health.py`: endpoints `/api/health` e `/api/health/reconnect` (2 testes).
- `tests/test_api_crud.py`: endpoints REST das Partes 1 e 2 e respostas de erro estruturadas (2 testes).
- `tests/test_dw_analytics.py`: agregações do DW (2020–2026), filtros por departamento/disciplina e estado vazio pré-Hop (2 testes).

---

## Tecnologias Utilizadas
- **Backend:** Python 3, FastAPI, Uvicorn, SQLAlchemy (`>= 2.0.0`), psycopg2-binary (`>= 2.9.9`), PyMongo (`>= 4.6.0`), Pydantic (`>= 2.5.0`), python-dotenv (`>= 1.0.0`), pandas (`>= 2.1.0`), httpx.
- **Frontend:** React 18, TypeScript, Vite, Recharts, Lucide React.
- **Bancos de Dados:** PostgreSQL (AWS RDS — Operacional e DW Esquema Estrela), MongoDB (NoSQL), SQLite & `InMemoryMongoClient` (fallback local).
