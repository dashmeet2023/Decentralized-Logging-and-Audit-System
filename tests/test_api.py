"""
Integration tests using FastAPI TestClient.

These tests spin up the full application (with temporary SQLite nodes)
and exercise all REST endpoints end-to-end.
"""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path
from typing import Generator

import pytest
from fastapi.testclient import TestClient


# ---------------------------------------------------------------------------
# Helpers to get fresh module imports with patched config
# ---------------------------------------------------------------------------

def _reload_app_modules():
    """Remove cached app modules so fresh imports pick up patched config."""
    to_remove = [k for k in sys.modules if k.startswith("app")]
    for mod in to_remove:
        del sys.modules[mod]


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture()
def tmp_node_paths(tmp_path: Path) -> list[Path]:
    """Return 3 temporary SQLite paths for test isolation."""
    return [tmp_path / f"node_{i}" / "audit.db" for i in range(3)]


@pytest.fixture()
def client(tmp_node_paths: list[Path]) -> Generator[TestClient, None, None]:
    """
    Provide a TestClient with the app configured to use temporary nodes.
    App modules are reloaded fresh for each test so config patches take effect.
    """
    _reload_app_modules()

    import app.config as cfg
    cfg.NODE_PATHS = tmp_node_paths
    cfg.NUM_NODES = len(tmp_node_paths)

    # Import and rebuild after patching config
    import app.registry as registry
    import app.scheduler as scheduler

    registry.initialise_nodes()

    # Stub out the scheduler so no background task runs during tests
    _original_start = scheduler.start_scheduler
    _original_stop = scheduler.stop_scheduler
    scheduler.start_scheduler = lambda: None
    scheduler.stop_scheduler = lambda: None

    from app.main import app as fastapi_app

    with TestClient(fastapi_app, raise_server_exceptions=True) as c:
        yield c

    # Restore
    scheduler.start_scheduler = _original_start
    scheduler.stop_scheduler = _original_stop
    _reload_app_modules()


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

def _post_entry(
    client: TestClient,
    actor: str = "alice",
    action: str = "CREATE",
    resource: str = "doc:1",
    metadata: dict | None = None,
) -> dict:
    payload = {
        "actor": actor,
        "action": action,
        "resource": resource,
        "metadata": metadata or {},
    }
    resp = client.post("/logs", json=payload)
    assert resp.status_code == 201, resp.text
    return resp.json()


# ---------------------------------------------------------------------------
# POST /logs
# ---------------------------------------------------------------------------

class TestCreateLog:
    def test_create_returns_201(self, client: TestClient):
        entry = _post_entry(client)
        assert entry["index"] == 0
        assert entry["actor"] == "alice"
        assert len(entry["entry_hash"]) == 64
        assert entry["prev_hash"] == "0" * 64

    def test_sequential_indices_and_chaining(self, client: TestClient):
        e0 = _post_entry(client)
        e1 = _post_entry(client, actor="bob", action="DELETE")
        assert e0["index"] == 0
        assert e1["index"] == 1
        # Chain link: e1.prev_hash == e0.entry_hash
        assert e1["prev_hash"] == e0["entry_hash"]

    def test_metadata_round_trip(self, client: TestClient):
        meta = {"file": "report.pdf", "size": 1024, "tags": ["audit", "finance"]}
        entry = _post_entry(client, metadata=meta)
        assert entry["metadata"] == meta

    def test_missing_required_fields_returns_422(self, client: TestClient):
        resp = client.post("/logs", json={"actor": "alice"})
        assert resp.status_code == 422


# ---------------------------------------------------------------------------
# GET /logs
# ---------------------------------------------------------------------------

class TestListLogs:
    def test_empty_list(self, client: TestClient):
        resp = client.get("/logs")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 0
        assert data["items"] == []

    def test_pagination(self, client: TestClient):
        for i in range(5):
            _post_entry(client, actor=f"user_{i}")
        resp = client.get("/logs?page=1&page_size=3")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 5
        assert len(data["items"]) == 3

    def test_second_page(self, client: TestClient):
        for i in range(5):
            _post_entry(client, actor=f"user_{i}")
        resp = client.get("/logs?page=2&page_size=3")
        data = resp.json()
        assert len(data["items"]) == 2  # only 2 left on page 2

    def test_filter_by_actor(self, client: TestClient):
        _post_entry(client, actor="alice")
        _post_entry(client, actor="bob")
        _post_entry(client, actor="alice")
        resp = client.get("/logs?actor=alice")
        data = resp.json()
        assert data["total"] == 2
        assert all(e["actor"] == "alice" for e in data["items"])

    def test_filter_by_action(self, client: TestClient):
        _post_entry(client, action="CREATE")
        _post_entry(client, action="DELETE")
        _post_entry(client, action="CREATE")
        resp = client.get("/logs?action=DELETE")
        data = resp.json()
        assert data["total"] == 1
        assert data["items"][0]["action"] == "DELETE"


# ---------------------------------------------------------------------------
# GET /logs/{index}
# ---------------------------------------------------------------------------

class TestGetSingleLog:
    def test_get_existing_entry(self, client: TestClient):
        created = _post_entry(client)
        resp = client.get(f"/logs/{created['index']}")
        assert resp.status_code == 200
        assert resp.json()["entry_hash"] == created["entry_hash"]

    def test_get_nonexistent_returns_404(self, client: TestClient):
        resp = client.get("/logs/9999")
        assert resp.status_code == 404


# ---------------------------------------------------------------------------
# GET /logs/verify – clean chain
# ---------------------------------------------------------------------------

class TestVerifyCleanChain:
    def test_empty_chain_valid(self, client: TestClient):
        resp = client.get("/logs/verify")
        assert resp.status_code == 200
        data = resp.json()
        assert data["all_nodes_valid"] is True
        assert data["nodes_in_agreement"] is True

    def test_clean_chain_valid(self, client: TestClient):
        for _ in range(4):
            _post_entry(client)
        resp = client.get("/logs/verify")
        data = resp.json()
        assert data["all_nodes_valid"] is True
        assert data["nodes_in_agreement"] is True
        for node in data["node_results"]:
            assert node["valid"] is True
            assert node["first_broken_index"] is None

    def test_node_count_in_response(self, client: TestClient):
        resp = client.get("/logs/verify")
        data = resp.json()
        assert len(data["node_results"]) == 3


# ---------------------------------------------------------------------------
# GET /logs/verify – tampered node  ← KEY INTEGRATION TEST
# ---------------------------------------------------------------------------

class TestVerifyTamperedNode:
    def test_detect_tampered_entry_on_one_node(
        self, client: TestClient, tmp_node_paths: list[Path]
    ):
        """
        Directly edit node_0's SQLite DB to simulate an attacker modifying
        a stored record.  The verify endpoint must catch it and still report
        node_1 and node_2 as valid.
        """
        # Write entries via the API
        for i in range(3):
            _post_entry(client, actor=f"user_{i}", action="READ", resource=f"res:{i}")

        # Directly tamper with node_0's stored data (bypass the API entirely)
        db_path = str(tmp_node_paths[0])
        conn = sqlite3.connect(db_path)
        conn.execute("UPDATE audit_log SET actor = 'HACKER' WHERE idx = 1")
        conn.commit()
        conn.close()

        resp = client.get("/logs/verify")
        assert resp.status_code == 200
        data = resp.json()

        # Overall result must flag tampering
        assert data["all_nodes_valid"] is False

        # node_0 must be flagged
        node0 = next(n for n in data["node_results"] if n["node_id"] == 0)
        assert node0["valid"] is False
        assert node0["first_broken_index"] is not None
        assert node0["first_broken_index"] <= 1  # tampered at idx=1

        # node_1 and node_2 must remain valid (untampered replicas)
        for node in data["node_results"]:
            if node["node_id"] != 0:
                assert node["valid"] is True, f"node {node['node_id']} should be valid"


# ---------------------------------------------------------------------------
# GET /logs/status
# ---------------------------------------------------------------------------

class TestStatus:
    def test_status_ok(self, client: TestClient):
        resp = client.get("/logs/status")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert data["node_count"] == 3
        assert data["uptime_seconds"] >= 0

    def test_status_includes_total_entries(self, client: TestClient):
        _post_entry(client)
        _post_entry(client)
        resp = client.get("/logs/status")
        data = resp.json()
        assert data["total_entries"] == 2
