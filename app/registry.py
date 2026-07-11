"""
Node registry – manages all storage replicas and provides a single façade
for the rest of the application.
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Any, Optional

from app.chain import compute_entry_hash, validate_chain
from app.config import GENESIS_HASH, NODE_PATHS
from app.models import LogEntryCreate, NodeVerificationResult
from app.storage import StorageNode

# ---------------------------------------------------------------------------
# Singleton registry
# ---------------------------------------------------------------------------

_nodes: list[StorageNode] = []
_lock = asyncio.Lock()       # serialise appends across concurrent requests


def initialise_nodes() -> None:
    """Create / open all storage nodes.  Called once at startup."""
    global _nodes
    _nodes = [StorageNode(i, path) for i, path in enumerate(NODE_PATHS)]


def get_nodes() -> list[StorageNode]:
    return _nodes


# ---------------------------------------------------------------------------
# Write path
# ---------------------------------------------------------------------------

async def append_entry(payload: LogEntryCreate) -> dict[str, Any]:
    """Atomically append a new entry to all nodes and return the entry dict."""

    async with _lock:
        # ── Determine chain state from node 0 (primary for sequencing) ──
        primary = _nodes[0]
        last = primary.get_last_entry()

        if last is None:
            new_index = 0
            prev_hash = GENESIS_HASH
        else:
            new_index = last["index"] + 1
            prev_hash = last["entry_hash"]

        timestamp = datetime.now(timezone.utc).isoformat()

        entry_hash = compute_entry_hash(
            index=new_index,
            timestamp=timestamp,
            actor=payload.actor,
            action=payload.action,
            resource=payload.resource,
            metadata=payload.metadata,
            prev_hash=prev_hash,
        )

        entry_data: dict[str, Any] = {
            "index": new_index,
            "timestamp": timestamp,
            "actor": payload.actor,
            "action": payload.action,
            "resource": payload.resource,
            "metadata": payload.metadata,
            "prev_hash": prev_hash,
            "entry_hash": entry_hash,
        }

        # ── Write to ALL nodes in parallel ──
        loop = asyncio.get_running_loop()

        async def _write_to_node(node: StorageNode) -> None:
            await loop.run_in_executor(
                None,
                lambda n=node: n.append(
                    index=new_index,
                    timestamp=timestamp,
                    actor=payload.actor,
                    action=payload.action,
                    resource=payload.resource,
                    metadata=payload.metadata,
                    prev_hash=prev_hash,
                    entry_hash=entry_hash,
                ),
            )

        await asyncio.gather(*[_write_to_node(n) for n in _nodes])

        return entry_data


# ---------------------------------------------------------------------------
# Read paths (always use primary node for queries; verification uses all)
# ---------------------------------------------------------------------------

def get_entry(index: int) -> Optional[dict[str, Any]]:
    return _nodes[0].get_by_index(index)


def list_entries(
    page: int,
    page_size: int,
    actor: Optional[str],
    action: Optional[str],
) -> tuple[list[dict[str, Any]], int]:
    primary = _nodes[0]
    items = primary.list_entries(page=page, page_size=page_size, actor=actor, action=action)
    total = primary.count_filtered(actor=actor, action=action)
    return items, total


# ---------------------------------------------------------------------------
# Integrity verification
# ---------------------------------------------------------------------------

def verify_all_nodes() -> list[NodeVerificationResult]:
    """Run full chain validation on every node and return per-node results."""
    results: list[NodeVerificationResult] = []

    for node in _nodes:
        try:
            entries = node.get_all_entries_ordered()
            valid, broken_at = validate_chain(entries, GENESIS_HASH)
            results.append(
                NodeVerificationResult(
                    node_id=node.node_id,
                    path=str(node.db_path),
                    valid=valid,
                    total_entries=len(entries),
                    first_broken_index=broken_at,
                )
            )
        except Exception as exc:  # noqa: BLE001
            results.append(
                NodeVerificationResult(
                    node_id=node.node_id,
                    path=str(node.db_path),
                    valid=False,
                    total_entries=0,
                    error=str(exc),
                )
            )

    return results


def nodes_in_agreement(results: list[NodeVerificationResult]) -> bool:
    """True when every node has the same number of entries and all valid."""
    if not results:
        return True
    counts = {r.total_entries for r in results}
    all_valid = all(r.valid for r in results)
    return all_valid and len(counts) == 1
