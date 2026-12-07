# Pesquisa e estudo de SGBDs NoSQL (Parte 2 · Projeto Lógico)

Pesquisa pedida no enunciado: levantar SGBDs NoSQL e suas representações, escolher o que será
usado e estudar métodos de mapeamento do modelo relacional (ou conceitual) para o modelo escolhido.
O resultado do mapeamento está em [`MAPEAMENTO_NOSQL.md`](MAPEAMENTO_NOSQL.md).

## 1. Famílias de bancos NoSQL

| Família | Como representa os dados | Exemplos | Pontos fortes | Pontos fracos |
|---|---|---|---|---|
| **Chave-valor** | par chave → valor opaco (ou estruturas simples) | Redis, Amazon DynamoDB | leitura/escrita por chave muito rápida; escala fácil | consulta só pela chave (ou índices limitados); sem estrutura interna consultável |
| **Documento** | documentos JSON/BSON aninháveis, agrupados em coleções | MongoDB, CouchDB | esquema flexível; documento reflete o objeto da aplicação; índices secundários e consultas ricas | junções e integridade entre coleções ficam por conta da aplicação |
| **Colunar (famílias de colunas)** | linhas com colunas agrupadas em famílias; modelagem guiada pelas consultas | Apache Cassandra, HBase | gravação em grande volume e escala horizontal; alta disponibilidade | modelagem é por consulta (dado duplicado); consultas ad hoc são limitadas |
| **Grafo** | nós e arestas com propriedades | Neo4j | consultas sobre relacionamentos profundos (caminhos, recomendação) | menos indicado para grandes cargas tabulares e agregações |

Fundamento comum: em vez das propriedades ACID rígidas do relacional, muitos bancos NoSQL priorizam
disponibilidade e escala horizontal (teorema CAP, modelo BASE). Bancos de documento como o MongoDB
oferecem transações multi-documento em replica set, com custo de desempenho, e o modelo de dados é
pensado para evitar a necessidade delas.

## 2. Comparação para o nosso caso

O banco `universidade` tem **16 tabelas com muitas relações** (N:N com atributos como `cursa.nota`,
FKs encadeadas, atributos multivalorados em `usuario`) e será lido pelo ETL (Parte 3) junto com o
Postgres e os CSVs, além de receber CRUD por uma aplicação.

| Critério | Chave-valor | **Documento (MongoDB)** | Colunar | Grafo |
|---|---|---|---|---|
| Representar tabelas com vários atributos tipados | fraco (valor opaco) | **bom** (campos, tipos BSON, arrays) | bom | médio |
| Atributo multivalorado (`email[]`, `telefone[]`) | precisa serializar | **natural** (array no documento) | coleções/listas | propriedade de nó |
| Garantir NOT NULL, domínio e chave | quase nada | **`$jsonSchema` + índices únicos** | limitado | restrições de unicidade e de existência |
| Consultar por vários campos (CRUD, ETL) | só por chave | **índices secundários e consultas** | só pelas colunas da chave | por padrões de grafo |
| Integridade referencial | não | **não nativa** (feita no serviço) | não | relacionamento é aresta (sem FK declarativa) |
| Adequação ao ETL (ler e juntar por chave natural) | baixa | **alta** (documento ≈ linha) | média | média |
| Disponível como serviço na AWS e exigido no enunciado | DynamoDB/ElastiCache | **sim** | Keyspaces | Neptune |

## 3. SGBD escolhido: MongoDB

O enunciado define o **MongoDB hospedado na AWS** para a Parte 2, e a pesquisa acima confirma a
escolha para este esquema:

* o modelo de **documento** representa cada linha de tabela como um documento com campos tipados,
  e os atributos multivalorados viram arrays, sem tabela auxiliar;
* **`$jsonSchema`** dá `NOT NULL`, domínio (`enum`, faixas, `pattern`) e tipos, e **índices únicos**
  dão PK e UNIQUE, ou seja, as restrições de chave, domínio e not null do enunciado têm suporte nativo;
* a **integridade referencial não é nativa**, é o ponto fraco para este esquema. Foi tratada na camada de
  serviço (`ReferentialIntegrity`), com as regras de `ON DELETE` do script (ver `MAPEAMENTO_NOSQL.md`);
* índices secundários e consultas por vários campos atendem o CRUD e a leitura do ETL.

Alternativas descartadas: chave-valor não consulta por campo nem valida estrutura; colunar exige
modelar por consulta (duplicação de dado) e não traz ganho para um esquema pequeno e relacional;
grafo é forte para caminhos e recomendações, e nossas consultas são de CRUD e carga em lote.

## 4. Métodos de mapeamento relacional → documento

Passos seguidos (a partir do esquema lógico relacional, que já tem as cardinalidades):

1. **Levantar entidades, relacionamentos e cardinalidades** (as 16 tabelas e as FKs do script).
2. **Levantar os padrões de acesso**: o CRUD escreve e lê cada entidade pela chave; o ETL lê turmas com
   professores (`leciona`) e matrículas/notas (`cursa`).
3. **Decidir embutir ou referenciar** para cada relacionamento:
   * 1:1 e 1:poucos, lido junto e dependente do pai → **embutir**;
   * 1:N sem limite, N:N, ou entidade com vida própria → **referenciar** (guardar a chave natural);
   * atributo multivalorado → **array** no documento.
4. **Traduzir as restrições**: PK/UNIQUE → índice único (parcial quando há coluna anulável); NOT NULL
   e domínio → `$jsonSchema` (e validação na aplicação); FK → verificação e regra `ON DELETE` na camada de
   serviço, já que o MongoDB não tem FOREIGN KEY.
5. **Aplicar padrões de modelagem quando houver ganho** (catálogo de padrões do MongoDB): por exemplo
   *referência estendida* (copiar um campo de leitura frequente do documento referenciado) e *subconjunto*
   (embutir só a parte mais usada de uma relação grande). Neste projeto, a leitura é feita por chave e pelo
   ETL, então **não houve desnormalização**, e cada tabela virou uma coleção referenciada pela chave natural.
6. **Validar**: carregar as linhas do script original e conferir contagens e restrições (testes automáticos em
   `tests/test_script_loader.py` e `tests/test_nosql_catalog.py`).

Observação: a desnormalização (embutir dados da turma dentro de `estudantes`, por exemplo) reduziria
leituras, mas duplicaria dados e complicaria as atualizações (a nota teria de ser mudada em dois lugares).
Como o ETL já lê `cursa` como linhas independentes, preferimos manter a forma normalizada.

## 5. Referências para consulta

* MongoDB, *Data Modeling*: <https://www.mongodb.com/docs/manual/data-modeling/>
* MongoDB, *Schema Validation*: <https://www.mongodb.com/docs/manual/core/schema-validation/>
* MongoDB, *Unique Indexes*: <https://www.mongodb.com/docs/manual/core/index-unique/> e *Partial Indexes*:
  <https://www.mongodb.com/docs/manual/core/index-partial/>
* Apache Cassandra: <https://cassandra.apache.org/> · Neo4j: <https://neo4j.com/> · Redis: <https://redis.io/> ·
  Amazon DynamoDB: <https://aws.amazon.com/dynamodb/>
