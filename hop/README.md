# Projeto Apache Hop: carga do esquema estrela

Pipelines que levam os dados do Postgres operacional (Parte 1), do MongoDB (Parte 2) e dos CSVs da UFS para o `universidade_dw`.

```
hop/
├── project-config.json        configuração do projeto (variável DIR_DADOS_UFS = hop/dados)
├── wf_carga_dw.hwf            workflow que roda tudo em sequência
├── pipelines/
│   ├── p_dim_departamento.hpl
│   ├── p_dim_disciplina.hpl
│   ├── p_dim_professor.hpl
│   ├── p_dim_semestre.hpl
│   └── p_fato_turma.hpl
├── metadata/                  conexões pg_operacional e mongo_nosql (origens) e pg_dw (destino), só com variáveis
├── environments/
│   └── exemplo-config.json    modelo do environment (os de verdade ficam fora do git, porque têm senha)
└── dados/                     CSVs do dados.ufs.br
```

## Preparar uma máquina

Precisa do Apache Hop 2.20 com Java 21 e do **plugin do MongoDB**, que não vem no zip do Hop. Baixe do Maven Central e coloque na pasta do Hop assim:

```
plugins/tech/mongodb/hop-tech-mongodb-2.20.0.jar        org/apache/hop/hop-tech-mongodb/2.20.0
plugins/tech/mongodb/lib/bson-5.13.0.jar                org/mongodb/bson/5.13.0
plugins/tech/mongodb/lib/bson-record-codec-5.13.0.jar   org/mongodb/bson-record-codec/5.13.0
plugins/tech/mongodb/lib/mongodb-driver-core-5.13.0.jar org/mongodb/mongodb-driver-core/5.13.0
plugins/tech/mongodb/lib/mongodb-driver-sync-5.13.0.jar org/mongodb/mongodb-driver-sync/5.13.0
```

(cada jar fica em `https://repo1.maven.org/maven2/<caminho da direita>/<nome do jar>`).

1. Copie `environments/exemplo-config.json` para `environments/rds-config.json` e preencha host e senhas. Esse arquivo é ignorado pelo git.
2. Registre o projeto e o environment. Pelo Hop GUI: **Projects → Add project** (pasta `hop/` do repositório) e **Environments → Add environment** (apontando para o `rds-config.json`). Ou pela linha de comando, dentro da pasta do Hop:

   ```bat
   hop-conf.bat -pc -p=university-dw -ph="C:\caminho\university-dw-pipeline\hop" -pf=project-config.json
   hop-conf.bat -ec -e=rds -ep=university-dw -eu=Production -eg="C:\caminho\university-dw-pipeline\hop\environments\rds-config.json"
   ```

No dia da apresentação só muda o `rds-config.json`: os pipelines leem host, usuário e senha das variáveis `PG_OP_*` (Postgres da Parte 1), `MONGO_*` (MongoDB da Parte 2) e `PG_DW_*` (DW). A máquina da apresentação precisa alcançar o MongoDB na porta 27017: o security group da instância na AWS tem que liberar o IP dela.

## Rodar

No Hop GUI, escolha o projeto `university-dw` e o environment `rds`, abra `wf_carga_dw.hwf` e clique em Run. Pela linha de comando:

```bat
hop-run.bat -j=university-dw -e=rds -f="C:\caminho\university-dw-pipeline\hop\wf_carga_dw.hwf" -r=local
```

O workflow:
1. Garante as linhas "NÃO INFORMADO" (sk 0) em `dim_departamento` e `dim_professor`.
2. Roda as dimensões nesta ordem: departamento, disciplina, professor e semestre.
3. Por último roda a fato.

Cada etapa só começa se a anterior terminou sem erro.

## Como cada pipeline funciona

Todos seguem o mesmo desenho: leem o Postgres, o MongoDB e os CSVs, padronizam os campos (trim, maiúsculas, mesmos domínios), juntam as duas fontes e gravam no DW.

| Pipeline | Fontes | Decisões |
|---|---|---|
| `p_dim_departamento` | `universidade.departamento` + `unidades_academicas.csv` | Chave: sigla. Se a sigla vem das duas fontes, fica a da UFS. |
| `p_dim_disciplina` | `universidade.disciplina` + `componentes_curriculares.csv` | Chave: código. Da UFS só entra graduação (`nivel = G`). Se o código vem das duas fontes, fica o da UFS. |
| `p_dim_professor` | `universidade.professor` + `docentes.csv` + nomes das turmas | Chave: matrícula (Parte 1) ou nome em maiúsculas (UFS). Jornada e formação vão para o padrão da Parte 1 (`DE`, `40h`, `20h` / `Doutorado`…). Quem só aparece nas turmas fica com "NÃO INFORMADO". |
| `p_dim_semestre` | `universidade.semestre` + turmas 2020–2026 | Chave: (ano, período). Rótulo `2024.1`. |
| `p_fato_turma` | `turma` + `leciona` + `cursa` + turmas 2020–2026 | Uma linha por turma e professor. Na Parte 1 calcula matriculados, média, aprovados (nota ≥ 5) e reprovados. Na UFS descarta turmas `EXCLUIDA`/`CANCELADA`, separa os docentes e deixa as notas vazias. Depois busca as `sk_` nas dimensões. |

**Por que a carga não duplica:** cada pipeline lê de uma vez o que já está no DW e compara com os dados novos (*Merge rows (diff)*). Só as linhas novas são inseridas e só as que mudaram são atualizadas, em lote (*Synchronize after merge*). Rodar de novo não grava nada, e se alguém alterar um valor no DW, a próxima carga corrige.

Gravar linha a linha no RDS levaria horas: cada ida e volta custa ~120 ms e a fato tem ~92 mil linhas. Em lote, o workflow inteiro roda em menos de um minuto.

## Testar como na avaliação

1. Apague os dados como `admin` (o `etl_user` não tem permissão para isso):

   ```sql
   TRUNCATE dw.fato_turma, dw.dim_departamento, dw.dim_disciplina, dw.dim_professor, dw.dim_semestre RESTART IDENTITY;
   ```

2. Rode o workflow e confira as contagens.
3. Rode de novo: as contagens não mudam.

## MongoDB

As coleções do MongoDB têm os mesmos campos das tabelas do Postgres, e cada pipeline lê as duas fontes. Quando a mesma linha vem das duas (as linhas originais do script estão nos dois bancos), vale a do Postgres, então nada é contado duas vezes. As linhas inseridas pelo CRUD de cada banco entram normalmente.
