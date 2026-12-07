# Mapeamento Relacional → MongoDB (Parte 2 · Projeto Lógico NoSQL)

Este documento mapeia as **16 tabelas** do script `universidade` (`schemas/universidade.sql`) para
coleções do MongoDB e explica como cada restrição (chave, integridade referencial, domínio e
`NOT NULL`) é garantida. Os nomes de campo, índices e regras citados aqui são os do código, e o teste
`tests/test_nosql_catalog.py` confere se as coleções e FKs do código estão neste documento.

## 1. Decisão de modelagem: embutir ou referenciar?

Critérios usados (os mesmos que a documentação de modelagem de dados do MongoDB descreve):

| Embutir o dado no documento quando… | Referenciar (outra coleção) quando… |
|---|---|
| é um atributo multivalorado ou uma relação 1:poucos | a relação é N:N ou 1:muitos sem limite |
| quase sempre é lido junto com o pai | é consultado sozinho ou por vários pais |
| o ciclo de vida depende do pai | tem ciclo de vida e atributos próprios |
| o tamanho é pequeno e limitado | pode crescer sem limite (documento pode passar de 16 MB) |

Resultado para o `universidade`:

* **Embutido:** só os atributos multivalorados de `usuario`, que no Postgres são `VARCHAR[]`:
  `usuarios.email[]` e `usuarios.telefone[]` (arrays dentro do documento).
* **Coleção própria para cada uma das 16 tabelas**, ligadas por **referência** (campo com a chave
  natural do documento referenciado). Motivos principais:
  * `leciona`, `cursa`, `plano` e `alocacao` são relações **N:N com atributos ou ciclo de vida
    próprios** (`cursa.nota`, `plano.ano`). Embutir `cursa` em `turmas` ou `estudantes` faria o
    array crescer com a quantidade de matrículas e obrigaria a consulta pelos dois lados
    (turma → alunos e aluno → turmas) a varrer documentos grandes;
  * o ETL da Parte 3 lê `turma`, `leciona` e `cursa` como linhas independentes e junta com o
    relacional pelas mesmas chaves. Manter uma coleção por tabela, com os mesmos nomes de
    colunas, torna essa junção direta.
* **Chave natural + `_id`:** o `_id` continua sendo o ObjectId automático. A PK da tabela vira
  um **índice único** sobre a chave natural (`cpf`, `mat_professor`, `cod_disc`…), e as FKs guardam
  essa chave natural, não o ObjectId.

## 2. Tabela → coleção

| # | Tabela | Coleção | Chave natural (PK) | Campos no MongoDB | Observações |
|---|---|---|---|---|---|
| 1 | `usuario` | `usuarios` | `cpf` | `cpf`, `nome`, `data_nascimento`, `email[]`, `telefone[]`, `login`, `senha` | arrays embutidos; `login` único |
| 2 | `curso` | `cursos` | `codigo` | `codigo`, `nome`, `grau`, `turno`, `campus`, `nivel` | `codigo` = texto de `idCurso` (`"1"`, `"2"`…) |
| 3 | `estudante` | `estudantes` | `matricula` | `matricula`, `usuario_cpf`, `mc`, `ano_ingresso` | `matricula` = `mat_estudante`; `usuario_cpf` = `cpf` (único) |
| 4 | `vinculo` | `vinculos` | `id_vinculo` | `id_vinculo`, `estudante_matricula`, `curso_codigo`, `data_entrada`, `status`, `data_saida` | `id_vinculo` = texto de `idVinculo` |
| 5 | `departamento` | `departamentos` | `cod_depto` | `cod_depto`, `nome`, `chefe`, `orcamento`, `comissal` | `chefe` referencia `professores` (ciclo com `professor.departamento`) |
| 6 | `professor` | `professores` | `mat_professor` | `mat_professor`, `cpf`, `departamento`, `formacao`, `data_admissao`, `tipo_jornada_trabalho`, `salario` | `cpf` único |
| 7 | `disciplina` | `disciplinas` | `cod_disc` | `cod_disc`, `nome`, `pre_req`, `creditos`, `depto_responsavel` | `pre_req` é auto-referência |
| 8 | `semestre` | `semestres` | `(ano, semestre)` | `ano`, `semestre`, `data_inicio`, `data_fom` | `data_fom` mantém o nome (com a grafia) da coluna original |
| 9 | `turma` | `turmas` | `id_turma` | `id_turma`, `cod_disc`, `numero`, `ano`, `semestre` | único `(cod_disc, numero, semestre, ano)` |
| 10 | `leciona` | `leciona` | `(id_turma, mat_professor)` | `id_turma`, `mat_professor` | N:N turma × professor |
| 11 | `cursa` | `cursa` | `(mat_estudante, id_turma)` | `mat_estudante`, `id_turma`, `nota` | N:N estudante × turma, com a nota |
| 12 | `projeto` | `projetos` | `id_projeto` | `id_projeto`, `descricao` | |
| 13 | `plano` | `planos` | `(mat_estudante, ano)` | `id_projeto`, `mat_professor`, `mat_estudante`, `ano` | |
| 14 | `sala` | `salas` | `id_sala` | `id_sala`, `descricao` | o script não tem linhas |
| 15 | `horario` | `horarios` | `id_horario` | `id_horario`, `dia`, `slot` | o script não tem linhas |
| 16 | `alocacao` | `alocacoes` | `(id_turma, id_horario)` | `id_turma`, `id_horario`, `id_sala` | o script não tem linhas; único `(id_horario, id_sala)` |

Convenções gerais:

* **Datas** são gravadas como string ISO `YYYY-MM-DD` (já era a convenção das 4 coleções do CRUD);
  o `$jsonSchema` valida o formato com `pattern`.
* **Valores `NULL`** do SQL viram **campo ausente** no documento. Por isso o `$jsonSchema` não
  lista como `required` as colunas anuláveis, e os índices únicos que envolvem colunas anuláveis são
  parciais (ver seção 3.1).
* **CPF** é string só de dígitos (até 13), correspondente a `NUMERIC(13)`.
* Os nomes de campo das 12 coleções do catálogo são **iguais aos das colunas do Postgres**
  (o ETL usa as mesmas chaves nas duas fontes). Nas 4 coleções do CRUD os nomes foram mantidos como já
  estavam na aplicação, com a correspondência da tabela acima.

## 3. Como cada restrição é garantida

As restrições são garantidas em **3 camadas**, de modo que uma falha em uma camada seja
pega pela seguinte:

| Camada | Onde está | O que garante |
|---|---|---|
| 1. Domínio | modelos Pydantic: `src/domain/models_nosql.py` (4 coleções) e `src/domain/models_nosql_catalog.py` (12) | `NOT NULL`, tipos, enums, faixas (`CHECK`), tamanhos |
| 2. Serviço | `NoSQLService`, `CatalogService` e `ReferentialIntegrity` (`src/services/`) | integridade referencial (FK), `ON DELETE`, chave imutável |
| 3. SGBD | `$jsonSchema` + índices (`mongo_schema_validators.py`, `catalog_schemas.py`) | `NOT NULL`, domínio, PK e UNIQUE, mesmo com escrita direta no banco |

### 3.1 Restrição de chave (PRIMARY KEY e UNIQUE)

PK e UNIQUE viram **índices únicos** do MongoDB (camada 3), e o serviço traduz o
`DuplicateKeyError` em `NoSQLIntegrityError`. PKs compostas viram índice único composto.

No SQL, `UNIQUE` não considera `NULL` igual a `NULL`. O MongoDB considera, então os UNIQUE sobre
colunas anuláveis usam `partialFilterExpression` (o índice só vale quando as colunas existem):
`uq_curso_nome_turno_campus_nivel`, `uq_professor_cpf`, `uq_turma_disc_numero_semestre_ano`,
`uq_alocacao_horario_sala`. `uq_usuario_login` usa `sparse`.

| Coleção | Índices (únicos em negrito) |
|---|---|
| `usuarios` | **uq_usuario_cpf** (cpf); **uq_usuario_login** (login) (sparse) |
| `cursos` | **uq_curso_codigo** (codigo); **uq_curso_nome_turno_campus_nivel** (nome, turno, campus, nivel) (parcial) |
| `estudantes` | **uq_estudante_matricula** (matricula); **uq_estudante_usuario_cpf** (usuario_cpf) |
| `vinculos` | **uq_vinculo_id** (id_vinculo); **uq_vinculo_estudante_curso** (estudante_matricula, curso_codigo); ix_vinculo_curso (curso_codigo) |
| `departamentos` | **uq_departamento_cod_depto** (cod_depto); ix_departamento_chefe (chefe) |
| `professores` | **uq_professor_mat** (mat_professor); **uq_professor_cpf** (cpf) (parcial); ix_professor_departamento (departamento) |
| `disciplinas` | **uq_disciplina_cod_disc** (cod_disc); ix_disciplina_pre_req (pre_req); ix_disciplina_depto (depto_responsavel) |
| `semestres` | **uq_semestre_ano_semestre** (ano, semestre) |
| `turmas` | **uq_turma_id** (id_turma); **uq_turma_disc_numero_semestre_ano** (cod_disc, numero, semestre, ano) (parcial); ix_turma_cod_disc (cod_disc); ix_turma_ano_semestre (ano, semestre) |
| `leciona` | **uq_leciona_turma_professor** (id_turma, mat_professor); ix_leciona_professor (mat_professor) |
| `cursa` | **uq_cursa_estudante_turma** (mat_estudante, id_turma); ix_cursa_turma (id_turma) |
| `projetos` | **uq_projeto_id** (id_projeto) |
| `planos` | **uq_plano_estudante_ano** (mat_estudante, ano); ix_plano_projeto (id_projeto); ix_plano_professor (mat_professor) |
| `salas` | **uq_sala_id** (id_sala) |
| `horarios` | **uq_horario_id** (id_horario) |
| `alocacoes` | **uq_alocacao_turma_horario** (id_turma, id_horario); **uq_alocacao_horario_sala** (id_horario, id_sala) (parcial); ix_alocacao_horario (id_horario); ix_alocacao_sala (id_sala) |

### 3.2 Integridade referencial (FOREIGN KEY)

O MongoDB **não tem FOREIGN KEY**. A integridade é feita pelo serviço, com as FKs declaradas em
`src/repositories/nosql/foreign_keys.py` (uma tabela única, lida por `src/services/nosql_integrity.py`):

* **Ao inserir/atualizar:** toda FK preenchida precisa apontar para um documento existente. FK
  composta (`turmas.ano, semestre`) com algum campo ausente não é checada (como o `MATCH SIMPLE` do SQL).
* **Ao remover:** aplica a regra de `ON DELETE` de cada FK que aponta para o documento. A remoção
  é feita em **duas fases**: primeiro monta o plano completo, inclusive as cascatas, e se algum
  `RESTRICT` for violado nada é alterado; depois executa.
* **ON UPDATE CASCADE** do script não é necessário: as chaves de negócio são **imutáveis**
  (`update` recusa alterar campo-chave), então nenhuma referência pode ficar para trás.
* Cada FK tem um índice de busca (`ix_*` ou o próprio índice único), para a checagem de dependentes
  não varrer a coleção. O teste `test_every_foreign_key_uses_declared_fields_and_indexed_targets` confere isso.

| Constraint (script) | Referência no MongoDB | ON DELETE no script | ON DELETE no MongoDB |
|---|---|---|---|
| `fk_usuario (estudante)` | `estudantes.usuario_cpf` → `usuarios.cpf` | SET NULL | **RESTRICT** |
| `fk_estudabte` | `vinculos.estudante_matricula` → `estudantes.matricula` | SET NULL | **RESTRICT** |
| `fk_curso` | `vinculos.curso_codigo` → `cursos.codigo` | SET NULL | **RESTRICT** |
| `fk_usuario (professor)` | `professores.cpf` → `usuarios.cpf` | SET NULL | **SET NULL** |
| `fk_alocacao` | `professores.departamento` → `departamentos.cod_depto` | SET NULL | **SET NULL** |
| `fk_chefia` | `departamentos.chefe` → `professores.mat_professor` | SET NULL | **SET NULL** |
| `fk_projeto` | `planos.id_projeto` → `projetos.id_projeto` | CASCADE | **CASCADE** |
| `fk_professor (plano)` | `planos.mat_professor` → `professores.mat_professor` | SET NULL | **SET NULL** |
| `fk_mat_estudante` | `planos.mat_estudante` → `estudantes.matricula` | SET NULL | **RESTRICT** |
| `fk_pre_req` | `disciplinas.pre_req` → `disciplinas.cod_disc` | SET NULL | **SET NULL** |
| `fk_responsavel` | `disciplinas.depto_responsavel` → `departamentos.cod_depto` | SET NULL | **SET NULL** |
| `fk_disciplina` | `turmas.cod_disc` → `disciplinas.cod_disc` | CASCADE | **CASCADE** |
| `fk_semestre` | `turmas.ano, semestre` → `semestres.ano, semestre` | NO ACTION | **RESTRICT** |
| `fk_turma (leciona)` | `leciona.id_turma` → `turmas.id_turma` | CASCADE | **CASCADE** |
| `fk_professor (leciona)` | `leciona.mat_professor` → `professores.mat_professor` | CASCADE | **CASCADE** |
| `fk_turma (cursa)` | `cursa.id_turma` → `turmas.id_turma` | CASCADE | **CASCADE** |
| `fk_estudante (cursa)` | `cursa.mat_estudante` → `estudantes.matricula` | CASCADE | **CASCADE** |
| `fk_alocacao_turma` | `alocacoes.id_turma` → `turmas.id_turma` | (sem FK) | **CASCADE** |
| `fk_alocacao_horario` | `alocacoes.id_horario` → `horarios.id_horario` | (sem FK) | **RESTRICT** |
| `fk_alocacao_sala` | `alocacoes.id_sala` → `salas.id_sala` | (sem FK) | **RESTRICT** |

### 3.3 Restrição de domínio e CHECK

| Restrição no script | Garantia no MongoDB |
|---|---|
| `tipo_jornada` (`20h`, `40h`, `DE`) | `enum` no `$jsonSchema` + `TipoJornada` no Pydantic |
| `tipo_formacao` (Graduação, Especialização, Mestrado, Doutorado) | `enum` + `TipoFormacao` |
| `status_estudante` (`Ativo`, `Cancelada`, `Formando`, `Graduado`) | `enum` + `StatusVinculo` (mesmos valores do enum do Postgres) |
| tipos de grau, turno e nível do curso | `enum` + `Literal` |
| `ck_orcamento` (`orcamento > 0`) | `minimum: 0` com `exclusiveMinimum` + `Field(gt=0)` |
| `ck_creditos` (`1 <= creditos < 12`) | `minimum: 1`, `maximum: 11` + `Field(ge=1, le=11)` |
| `tipo_cpf` (`NUMERIC(13)`) | `pattern ^[0-9]{1,13}$` + validador de CPF |
| `matricula` (até 7 caracteres), `cod_depto` (5), `cod_disc` (8)… | `maxLength` + validadores de tamanho |
| datas | `pattern` ISO no `$jsonSchema` + `date` no Pydantic |

### 3.4 NOT NULL

Toda coluna `NOT NULL` ou de PK entra em `required` no `$jsonSchema` (camada 3) e é campo
obrigatório no Pydantic (camada 1). Os schemas das 12 coleções do catálogo usam
`additionalProperties: false`: só as colunas da tabela são aceitas, como numa tabela relacional.

## 4. Diferenças em relação ao relacional (decisões do grupo)

Para ser transparente na apresentação, estas são as diferenças conscientes:

1. **`ON DELETE` das 4 coleções do CRUD é `RESTRICT`** (o script usa `SET NULL`). É a regra que já
   estava no `NoSQLService`: o CRUD bloqueia a remoção de usuário, estudante ou curso com dependentes
   e mostra a mensagem ao usuário, em vez de apagar a referência em silêncio. `estudantes.usuario_cpf` e
   `vinculos.*` também são obrigatórios no MongoDB (no SQL aceitam `NULL`).
2. **`planos.mat_estudante` é `RESTRICT`**, não `SET NULL`: a coluna faz parte da PK de `plano`, e no
   Postgres `SET NULL` numa coluna de PK faria o `DELETE` falhar de qualquer jeito.
3. **`alocacoes` tem FKs no MongoDB**, que o script não declara (`id_turma` CASCADE; `id_horario` e
   `id_sala` RESTRICT). O script não tem linhas nessa tabela; a escolha evita alocação apontando para
   turma, horário ou sala inexistente.
4. **`vinculos` tem índice único `(estudante_matricula, curso_codigo)`**, que não existe no script
   (no SQL o mesmo estudante pode ter dois vínculos com o mesmo curso). É uma regra de negócio que o
   CRUD já aplicava. Se não for desejada, basta remover o índice `uq_vinculo_estudante_curso`.
5. **`cursa.nota` aceita só 0 a 10**, e `semestres.semestre` só 0 a 4. O script não declara esses
   `CHECK`s; os limites seguem o uso (o ETL considera aprovado quem tem nota ≥ 5).
6. **`estudante.mc` é `DECIMAL(2)` no DDL**, o que no Postgres arredonda para inteiro (8,3 vira 8).
   O MongoDB guarda o valor do script como veio (8.3), com a faixa 0 a 10.
7. **Chaves seriais:** `idCurso` e `idVinculo` (SERIAL no Postgres) viram `codigo` e `id_vinculo` em
   texto na carga do script (`"1"`, `"2"`…). Os ids `id_turma`, `id_sala`, `id_horario` e `id_projeto`
   são informados pela aplicação (não há sequência no MongoDB).
8. **Atomicidade:** o MongoDB só garante atomicidade entre vários documentos com transações (exigem
   replica set). As cascatas do `ReferentialIntegrity` rodam em sequência, depois de planejadas.

## 5. Carga do script original

`python scripts/carregar_script_mongo.py` lê `schemas/universidade.sql`, interpreta os `INSERT` e
`UPDATE` e grava as linhas nas 16 coleções, **passando pelas mesmas 3 camadas** de restrição.
É idempotente (repetir não duplica) e convive com linhas inseridas pelo CRUD. Contagens esperadas:

| Coleção | Documentos | Coleção | Documentos |
|---|---|---|---|
| `usuarios` | 28 | `disciplinas` | 19 |
| `departamentos` | 6 | `semestres` | 2 |
| `professores` | 15 | `turmas` | 27 |
| `estudantes` | 13 | `leciona` | 22 |
| `cursos` | 5 | `cursa` | 77 |
| `vinculos` | 13 | `salas`, `horarios`, `alocacoes` | 0 |
| `projetos` | 5 | `planos` | 6 |

O `UPDATE departamento SET chefe = …` do script é aplicado depois que os professores existem
(quebra o ciclo `departamento.chefe` ↔ `professor.departamento`).

## 6. Como verificar

```bash
python -m unittest discover -s tests                # inclui os testes de restrição das 16 coleções
python scripts/carregar_script_mongo.py             # carga do script (mostra a contagem por coleção)
python scripts/demo_crud_mongo.py --require-aws     # CRUD com evidência (antes/depois) na AWS
```

Referências: documentação do MongoDB sobre
[validação de schema](https://www.mongodb.com/docs/manual/core/schema-validation/),
[índices únicos](https://www.mongodb.com/docs/manual/core/index-unique/),
[índices parciais](https://www.mongodb.com/docs/manual/core/index-partial/) e
[modelagem de dados](https://www.mongodb.com/docs/manual/data-modeling/).
