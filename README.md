# 🔐 Decentralized Audit Logging Service

A **tamper-evident**, **replicated** audit logging service built with Python 3.11+, FastAPI, and pure `hashlib` — **no external blockchain libraries**.

---

## Table of Contents

1. [Hash-Chain Tamper-Detection Mechanism](#hash-chain-tamper-detection-mechanism)
2. [Replicated-Node Decentralization](#replicated-node-decentralization)
3. [Project Structure](#project-structure)
4. [API Endpoints](#api-endpoints)
5. [Getting Started](#getting-started)
6. [Running Tests](#running-tests)
7. [Manual Tamper Demo](#manual-tamper-demo)

---

## Hash-Chain Tamper-Detection Mechanism

Every log entry is cryptographically linked to its predecessor, forming an **append-only hash chain** where any modification to historical data is immediately detectable.

### Entry Hash Construction

For each new log entry the service computes:

```
entry_hash = SHA256(
    str(index)    + "|" +
    timestamp     + "|" +
    actor         + "|" +
    action        + "|" +
    resource      + "|" +
    JSON(metadata, sort_keys=True) + "|" +
    prev_hash
)
```

| Field | Role |
|---|---|
| `index` | Zero-based sequence number in the chain |
| `timestamp` | ISO-8601 UTC wall-clock at insertion |
| `actor` | Identity that performed the action |
| `action` | Verb describing what happened (`CREATE`, `DELETE`, …) |
| `resource` | Resource identifier being acted upon |
| `metadata` | Arbitrary JSON context, serialised with **sorted keys** for determinism |
| `prev_hash` | `entry_hash` of the immediately preceding entry (genesis = `"000…0"` ×64) |

### Why Sorted-Key JSON?

Python dicts have insertion-ordered iteration since 3.7, so `{"b": 2, "a": 1}` and `{"a": 1, "b": 2}` would produce different JSON strings under naive serialisation. Using `json.dumps(metadata, sort_keys=True)` eliminates this ambiguity, ensuring two nodes that store the same data always compute identical hashes.

### Tamper Detection

`GET /logs/verify` re-walks the full chain on **every** storage node:

1. **Recomputes** each entry's hash from its stored fields.
2. **Compares** the recomputed hash against the stored `entry_hash`.
3. **Verifies** that each entry's `prev_hash` equals the `entry_hash` of its predecessor.

Any of the following is caught:

| Attack | How detected |
|---|---|
| Edit a field in an existing row | Recomputed hash ≠ stored `entry_hash` |
| Change `entry_hash` directly | Next entry's `prev_hash` breaks |
| Delete a middle entry | Next entry's `prev_hash` breaks |
| Reorder two entries | `prev_hash` chain breaks at the swap point |
| Replay a fabricated entry | Can't forge a valid hash without knowing the exact preceding hash |

---

## Replicated-Node Decentralization

The service writes **every** log entry to **three independent SQLite database files** simultaneously:

```
data/
  node_0/audit.db   ← node 0
  node_1/audit.db   ← node 1
  node_2/audit.db   ← node 2
```

### Write Path

Writes are dispatched **concurrently** (via `asyncio.gather`) under a single async lock that serialises sequence numbering. Either all nodes succeed or the error is surfaced to the caller.

```
POST /logs
   │
   ├── compute index & hash (using node 0 as primary sequencer)
   │
   ├── asyncio.gather ──┬── write to node 0
   │                    ├── write to node 1
   │                    └── write to node 2
   │
   └── return entry JSON
```

### Cross-Node Verification

`GET /logs/verify` returns a result object per node. **Cross-node agreement** is checked by comparing entry counts and validity:

- If an attacker compromises **one** node and alters a record, the other two nodes remain intact and flag the discrepancy.
- The response clearly identifies **which node** is tampered and at **which index** the chain breaks.

### Background Integrity Scheduler

An **APScheduler** `AsyncIOScheduler` task runs the full verification every **60 seconds** and logs warnings if any node fails. The most recent result is exposed at `GET /logs/status`.

---

## Project Structure

```
audit-service/
├── app/
│   ├── __init__.py
│   ├── main.py        ← FastAPI app + lifespan
│   ├── config.py      ← node paths, intervals, constants
│   ├── models.py      ← Pydantic request/response schemas
│   ├── chain.py       ← SHA-256 hash computation + chain validation
│   ├── storage.py     ← SQLite StorageNode class
│   ├── registry.py    ← multi-node write/read/verify façade
│   ├── router.py      ← FastAPI route handlers
│   └── scheduler.py   ← APScheduler background task
├── tests/
│   ├── __init__.py
│   ├── test_chain.py  ← hash + validation unit tests (30 assertions)
│   └── test_api.py    ← TestClient integration tests
├── requirements.txt
├── pyproject.toml
└── README.md
```

---

## API Endpoints

| Method | Path | Description |
|---|---|---|
| `POST` | `/logs` | Append a new audit entry |
| `GET` | `/logs` | List entries (paginated + filterable) |
| `GET` | `/logs/{index}` | Fetch single entry by chain index |
| `GET` | `/logs/verify` | Full integrity check across all nodes |
| `GET` | `/logs/status` | Service health + last background check |

Interactive documentation is available at **`/docs`** (Swagger UI) and **`/redoc`**.

---

## Getting Started

### Prerequisites

- Python 3.11+
- `pip` (or `pipenv` / `poetry`)

### Install

```bash
# (Recommended) create a virtual environment first
python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # Linux / macOS

pip install -r requirements.txt
```

### Run the Service

```bash
uvicorn app.main:app --reload
```

The service starts at **`http://127.0.0.1:8000`**.  
Open **`http://127.0.0.1:8000/docs`** for the interactive Swagger UI.

### Configuration

| Environment variable | Default | Description |
|---|---|---|
| `AUDIT_DATA_DIR` | `data` | Root directory for storage node files |

---

## Running Tests

```bash
pytest
```

Expected output:

```
========================= test session starts ==========================
collected 30 items

tests/test_chain.py::TestHashDeterminism::test_same_inputs_same_hash PASSED
tests/test_chain.py::TestHashDeterminism::test_hash_is_64_hex_chars PASSED
...
tests/test_api.py::TestVerifyTamperedNode::test_detect_tampered_entry_on_one_node PASSED
========================= 30 passed in X.XXs ===========================
```

---

## Manual Tamper Demo

1. **Start the service** and add some log entries:

```bash
uvicorn app.main:app --reload &

curl -s -X POST http://localhost:8000/logs \
  -H "Content-Type: application/json" \
  -d '{"actor":"alice","action":"CREATE","resource":"report:42","metadata":{"dept":"finance"}}' | python -m json.tool

# Add a few more…
curl -s -X POST http://localhost:8000/logs \
  -H "Content-Type: application/json" \
  -d '{"actor":"bob","action":"APPROVE","resource":"report:42","metadata":{}}' | python -m json.tool
```

2. **Verify** the chain is intact:

```bash
curl -s http://localhost:8000/logs/verify | python -m json.tool
# → "all_nodes_valid": true, "nodes_in_agreement": true
```

3. **Tamper** directly with node_0's SQLite file:

```bash
python - <<'EOF'
import sqlite3
conn = sqlite3.connect("data/node_0/audit.db")
conn.execute("UPDATE audit_log SET actor = 'HACKER' WHERE idx = 0")
conn.commit()
conn.close()
print("Tampered node_0!")
EOF
```

4. **Detect** the tampering:

```bash
curl -s http://localhost:8000/logs/verify | python -m json.tool
# → "all_nodes_valid": false
# → node_id 0: "valid": false, "first_broken_index": 0
# → node_id 1: "valid": true
# → node_id 2: "valid": true
```

The service correctly identifies that **node 0** has been compromised at **index 0**, while the other two replicas remain trustworthy. ✅

---

## Design Decisions

- **No external blockchain library**: the hash chain is implemented from scratch in ~50 lines of `hashlib` code (`app/chain.py`), keeping the implementation transparent and auditable.
- **Plain `sqlite3`** (not SQLAlchemy): zero schema migration overhead; the on-disk format is inspectable with any SQLite browser.
- **`asyncio.Lock` for sequencing**: guarantees that index assignment and parallel writes are atomic without a separate sequence table.
- **APScheduler `AsyncIOScheduler`**: integrates cleanly with the FastAPI/uvicorn event loop without spawning extra threads.
