"""Testes da API de health-check e status em tempo real dos 3 bancos."""

from __future__ import annotations

import unittest

from fastapi.testclient import TestClient

from src.api.dependencies import AppRuntime
from src.api.main import create_app
from src.infrastructure import Config


class TestApiHealth(unittest.TestCase):
    def setUp(self) -> None:
        cfg = Config(use_local_fallback=True, sqlite_in_memory=True)
        self.runtime = AppRuntime(config=cfg)
        self.app = create_app(runtime=self.runtime)
        self.client = TestClient(self.app)

    def tearDown(self) -> None:
        self.runtime.close()

    def test_health_endpoint_returns_three_databases(self) -> None:
        response = self.client.get("/api/health")
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["status"], "ok")
        self.assertTrue(payload["any_fallback"])
        keys = [db["key"] for db in payload["databases"]]
        self.assertEqual(keys, ["postgres_operacional", "mongodb", "postgres_dw"])
        for db in payload["databases"]:
            self.assertTrue(db["connected"])
            self.assertGreaterEqual(db["latency_ms"], 0.0)

    def test_reconnect_endpoint_returns_fresh_snapshot(self) -> None:
        response = self.client.post("/api/health/reconnect")
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(len(payload["databases"]), 3)
        self.assertIn("checked_at", payload)


if __name__ == "__main__":
    unittest.main()
