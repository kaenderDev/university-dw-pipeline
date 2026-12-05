# Dados abertos da UFS

Arquivos CSV baixados do Portal de Dados Abertos da UFS (<https://dados.ufs.br>, licença CC-BY) em 05/12/2026. Eles estão aqui exatamente como o portal os entrega: toda limpeza e junção acontece nos pipelines do Apache Hop.

Para baixar de novo (sobrescreve os arquivos desta pasta):

```bash
python scripts/download_ufs_data.py
```

| Arquivo | Conjunto no portal | Registros | Colunas |
|---|---|---:|---:|
| `unidades_academicas.csv` | `unidades_academicas` | 232 | 12 |
| `componentes_curriculares.csv` | `componentes_curriculares` | 20.125 | 28 |
| `docentes.csv` | `docentes` (só docentes **ativos**) | 1.810 | 9 |
| `turmas_2020.csv` … `turmas_2026.csv` | `turmas` (um arquivo por ano) | 80.862 | 18 |

Turmas por ano: 2020 = 11.217 · 2021 = 11.406 · 2022 = 10.673 · 2023 = 10.829 · 2024 = 11.955 · 2025 = 12.277 · 2026 = 12.505.

## Formato

Igual em todos os arquivos:

| Item | Valor |
|---|---|
| Separador | vírgula (`,`) |
| Delimitador de texto | aspas duplas (`"`) |
| Encoding | UTF-8, sem BOM |
| Fim de linha | LF |
| Cabeçalho | sim, na primeira linha |
| Datas | `dd/MM/yyyy` |
| Booleanos | `t` / `f` |

**Atenção:** `componentes_curriculares.csv` (coluna `ementa`) e os arquivos de turmas de 2021 a 2026 (coluna `local`) têm quebras de linha dentro de campos entre aspas. No *CSV file input* do Hop, marque **New line possible in fields?**. Sem isso, os registros se partem e as colunas desalinham.

## Mapeamento para o esquema estrela

### `dim_departamento` ← `unidades_academicas.csv`

| Destino | Coluna |
|---|---|
| `codigo_sigla` | `sigla` |
| `nome` | `nome` |

- A chave é `sigla`: 208 dos 210 valores de `componentes_curriculares.departamento` batem com ela, contra só 74 em `sigla_academica`.
- `nome` não é único. Há 20 nomes repetidos, como "DEPARTAMENTO DE QUÍMICA" (DQI em São Cristóvão e DQCI em Itabaiana). Nunca faça junção por nome.
- Carregue as 232 unidades, não só as de `tipo_academica = Departamento`. Há disciplinas que pertencem a programas de pós-graduação, residências e centros.
- As siglas `CAA` e `UFS` aparecem em 97 componentes, mas não estão no cadastro de unidades. Elas vão para a linha "NÃO INFORMADO".
- `sigla_academica` e `tipo_organizacional` vêm com espaços no fim. Use *trim* se for usá-las.

### `dim_disciplina` ← `componentes_curriculares.csv`

| Destino | Coluna |
|---|---|
| `codigo` | `codigo` |
| `nome` | `nome` |
| `departamento_responsavel` | `departamento` (sigla) |
| `cr_total` | `cr_total` |

- `cr_total` é o número de créditos: em 13.085 disciplinas, `ch_total = 15 × cr_total`.
- `codigo` **não é único**. 519 códigos se repetem entre níveis, por exemplo MAT0001 é "Introdução à Teoria dos Grafos" (G) e "Introdução à Teoria da Medida" (L). As turmas só trazem `codigo_componente` e `componente_curricular` (o nome), então a busca deve usar **código + nome** com *trim* e caixa alta. Isso resolve 2.884 das 2.885 linhas de turma ambíguas.
- Não filtre por `tipo_componente = DISCIPLINA`: 17.838 turmas são de `MODULO` ou `ATIVIDADES`.
- 27 códigos que aparecem nas turmas (61 linhas, como `PPGCO*` e `CULTP*`) não estão em componentes. Eles vão para a linha "NÃO INFORMADA".
- Colunas sem uso: `bibliografia` e `co_requisito` estão sempre vazias, `ch_ead` é sempre 0 e `ativo` é sempre `t`.

### `dim_professor` ← `docentes.csv` + coluna `docentes` das turmas

| Destino | Coluna |
|---|---|
| `nome` | `docentes.nome` / nomes separados de `turmas.docentes` |
| `tipo_jornada` | `tipo_jornada_trabalho` |
| `formacao` | `formacao` |
| `departamento_lotacao` | `lotacao` (texto) |

- `siape` vem mascarado (`308****`), com só 296 valores distintos para 1.810 docentes, então não serve de chave. `nome` é único (1.810 de 1.810) e é a chave natural.
- `docentes.csv` só lista docentes **ativos**. As turmas de 2020 a 2026 citam 3.558 nomes distintos, e só 1.803 deles estão no arquivo; os demais são aposentados, substitutos que saíram e professores externos. Por isso a dimensão é a união dos nomes das turmas com `docentes.csv`. Quem não estiver no arquivo recebe "NÃO INFORMADO" em jornada, formação e lotação.
- A lotação fica como texto, sem converter para sigla. 11 nomes de lotação são ambíguos (veja `dim_departamento`) e atingem 498 docentes.
- Para integrar com o banco operacional (enums `20h`/`40h`/`DE` e `Graduação`…`Doutorado`), padronize os domínios com um *Value mapper*. Por exemplo, `DEDICAÇÃO EXCLUSIVA` → `DE`, `40 HORAS SEMANAIS` → `40h` e `DOUTORADO` → `Doutorado`.

### `dim_semestre` ← `ano` + `periodo` das turmas

| Destino | Coluna |
|---|---|
| `ano` | `ano` |
| `periodo` | `periodo` |
| `rotulo_semestre` | `ano` + `.` + `periodo` (ex.: `2024.1`) |

- O período 1 e o 2 são os semestres regulares. O período 0 são turmas anuais (1.882, a maioria de residências `RMU*`, com início em março). O 3 e o 4 são turmas de férias (297).
- A coluna `ano` sempre bate com o ano do nome do arquivo, então não é preciso extrair o ano do nome.

### `fato_turma` ← `turmas_2020.csv` … `turmas_2026.csv`

| Destino | Origem |
|---|---|
| `sk_professor` | busca por nome, depois de separar `docentes` |
| `sk_disciplina` | busca por `codigo_componente` + `componente_curricular` |
| `sk_departamento` | departamento da disciplina (as turmas não têm coluna de departamento) |
| `sk_semestre` | busca por `ano` + `periodo` |
| `codigo_turma` | `codigo_turma` |
| `num_discentes_matriculados` | `matriculados` |
| `fonte_origem` | constante `UFS` |
| `media_notas`, `num_aprovados`, `num_reprovados` | não existem nos CSVs; ficam nulos nas linhas da UFS |

- A granularidade é turma × professor. A coluna `docentes` lista vários nomes separados por `, ` em 12.773 turmas, então use *Split field to rows*. As 169 turmas sem docente vão para o professor "NÃO INFORMADO".
- Descarte `situacao_turma` = `EXCLUIDA` (791) e `CANCELADA` (326), porque essas turmas não aconteceram. Mantenha `CONSOLIDADA`, `ABERTA` (turmas em andamento) e `INTERROMPIDA`.
- O CSV não tem identificador de turma. A combinação (`codigo_componente`, `codigo_turma`, `ano`, `periodo`) se repete em 195 casos de turmas diferentes (outro campus ou outro docente), então não a use como chave: `id_fato` é substituto.
- Colunas sem uso: `local` (texto livre com `<br/>`), `descricao_horario`, `capacidade_aluno` (vazia em 1.373 a 2.695 turmas por ano e menor que `matriculados` em 4.599), `total_solicitacoes`, `data_consolidacao`, `campus_turma`, `modalidade_educacao`, `tipo`, `data_inicio` e `data_fim`.
