"""Integridade referencial (FOREIGN KEY) sobre as 16 coleções do MongoDB.

O MongoDB não valida FKs. Este módulo faz o papel do SGBD relacional:

* ``check_references``: antes de gravar, cada FK preenchida precisa apontar para um documento
  que existe (FK composta com algum campo nulo não é checada, como no MATCH SIMPLE do SQL);
* ``delete``: aplica a regra de ON DELETE de cada FK que aponta para o documento removido.

A remoção é feita em duas fases. Primeiro monta o plano completo, incluindo as cascatas, e falha
sem alterar nada se algum RESTRICT for violado. Só então executa o plano. Isso evita deixar a
remoção pela metade quando a violação aparece no meio da cascata.

Limite conhecido: o MongoDB só garante atomicidade entre documentos com transações (exigem
replica set). Aqui as operações do plano rodam em sequência, sem transação.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from src.infrastructure.mongo_connection import MongoConnection
from src.repositories.nosql.foreign_keys import (
    CASCADE,
    RESTRICT,
    SET_NULL,
    ForeignKey,
    foreign_keys_of,
    foreign_keys_to,
)
from src.services.nosql_errors import NoSQLIntegrityError


@dataclass
class DeletePlan:
    """Resultado da fase de planejamento de uma remoção."""

    deletes: list[tuple[str, Any]] = field(default_factory=list)  # (coleção, _id)
    unsets: list[tuple[str, Any, tuple[str, ...]]] = field(default_factory=list)  # (coleção, _id, campos)

    def summary(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for collection, _ in self.deletes:
            counts[collection] = counts.get(collection, 0) + 1
        return counts


class ReferentialIntegrity:
    """Aplica as FKs de ``FOREIGN_KEYS`` sobre as coleções do banco ativo."""

    def __init__(self, connection: MongoConnection) -> None:
        self.connection = connection

    def _collection(self, name: str) -> Any:
        return self.connection.get_collection(name)

    # ------------------------------------------------------------------ gravação (INSERT/UPDATE)

    def check_references(self, collection: str, document: dict[str, Any]) -> None:
        """Garante que toda FK preenchida de ``document`` aponta para um documento existente."""
        for fk in foreign_keys_of(collection):
            values = [document.get(name) for name in fk.fields]
            if any(value is None for value in values):
                continue
            target_filter = dict(zip(fk.ref_fields, values, strict=True))
            if self._collection(fk.ref_collection).find_one(target_filter) is None:
                shown = ", ".join(f"{k}={v!r}" for k, v in target_filter.items())
                raise NoSQLIntegrityError(
                    f"Integridade referencial violada: não existe documento em '{fk.ref_collection}' com {shown}.",
                    field=fk.fields[0],
                    constraint=fk.label,
                    suggestion=f"Cadastre antes o registro em '{fk.ref_collection}' ou use uma chave existente.",
                )

    # ------------------------------------------------------------------ remoção (ON DELETE)

    def _dependents(self, fk: ForeignKey, document: dict[str, Any]) -> list[dict[str, Any]]:
        values = [document.get(name) for name in fk.ref_fields]
        if any(value is None for value in values):
            return []
        dependent_filter = dict(zip(fk.fields, values, strict=True))
        return list(self._collection(fk.collection).find(dependent_filter))

    def plan_delete(self, collection: str, document: dict[str, Any]) -> DeletePlan:
        """Monta o plano de remoção de ``document`` (sem alterar nada). Lança em caso de RESTRICT."""
        plan = DeletePlan()
        self._plan(collection, document, plan, visiting=set())
        return plan

    def _plan(
        self,
        collection: str,
        document: dict[str, Any],
        plan: DeletePlan,
        visiting: set[tuple[str, Any]],
    ) -> None:
        marker = (collection, document["_id"])
        if marker in visiting:
            return
        visiting.add(marker)
        plan.deletes.append(marker)

        for fk in foreign_keys_to(collection):
            dependents = [
                dep
                for dep in self._dependents(fk, document)
                if (fk.collection, dep["_id"]) not in visiting
            ]
            if not dependents:
                continue
            if fk.on_delete == RESTRICT:
                first = dependents[0]
                key_view = {name: first.get(name) for name in fk.fields}
                raise NoSQLIntegrityError(
                    f"Remoção bloqueada (RESTRICT): '{collection}' é referenciado por "
                    f"{len(dependents)} documento(s) de '{fk.collection}' (por exemplo {key_view}).",
                    field=fk.ref_fields[0],
                    constraint=f"ON DELETE RESTRICT ({fk.label})",
                    suggestion=f"Remova ou altere antes os documentos dependentes em '{fk.collection}'.",
                )
            if fk.on_delete == CASCADE:
                for dep in dependents:
                    self._plan(fk.collection, dep, plan, visiting)
            elif fk.on_delete == SET_NULL:
                for dep in dependents:
                    plan.unsets.append((fk.collection, dep["_id"], fk.fields))

    def apply(self, plan: DeletePlan) -> None:
        """Executa o plano: primeiro zera as referências (SET NULL), depois remove os documentos."""
        removed = {marker for marker in plan.deletes}
        for collection, doc_id, fields in plan.unsets:
            if (collection, doc_id) in removed:
                continue
            self._collection(collection).update_one({"_id": doc_id}, {"$unset": {name: "" for name in fields}})
        # remove os dependentes antes do documento raiz (ordem inversa do planejamento)
        for collection, doc_id in reversed(plan.deletes):
            self._collection(collection).delete_one({"_id": doc_id})

    def delete(self, collection: str, key_filter: dict[str, Any]) -> DeletePlan | None:
        """Remove o documento que casa com ``key_filter`` aplicando ON DELETE. None se não existe."""
        document = self._collection(collection).find_one(key_filter)
        if document is None:
            return None
        plan = self.plan_delete(collection, document)
        self.apply(plan)
        return plan
