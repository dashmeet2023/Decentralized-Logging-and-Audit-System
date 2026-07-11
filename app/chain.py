"""
Hash-chain cryptographic utilities.

Each entry's canonical hash is:
    SHA256( index | timestamp | actor | action | resource | metadata | prev_hash )

where `metadata` is serialised with sorted keys (deterministic JSON) and all
fields are joined as UTF-8 bytes separated by pipe characters '|'.
"""
from __future__ import annotations

import hashlib
import json
from typing import Any


# ---------------------------------------------------------------------------
# Core hashing
# ---------------------------------------------------------------------------

def _serialise_metadata(metadata: dict[str, Any]) -> str:
    """Return a deterministic JSON string for arbitrary metadata."""
    return json.dumps(metadata, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def compute_entry_hash(
    index: int,
    timestamp: str,
    actor: str,
    action: str,
    resource: str,
    metadata: dict[str, Any],
    prev_hash: str,
) -> str:
    """Compute the canonical SHA-256 hash for a log entry.

    The preimage is the pipe-delimited concatenation of all fields, with
    metadata serialised as sorted-key JSON.  This is intentionally simple
    and deterministic so that independent nodes can reproduce the value.
    """
    preimage = "|".join(
        [
            str(index),
            timestamp,
            actor,
            action,
            resource,
            _serialise_metadata(metadata),
            prev_hash,
        ]
    )
    return hashlib.sha256(preimage.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------
# Chain validation
# ---------------------------------------------------------------------------

def validate_chain(entries: list[dict[str, Any]], genesis_hash: str) -> tuple[bool, int | None]:
    """Validate an ordered list of raw entry dicts.

    Returns:
        (True, None)               – chain is intact
        (False, broken_index)      – first index where tampering is detected
    """
    if not entries:
        return True, None

    expected_prev = genesis_hash

    for entry in entries:
        idx = entry["index"]

        # 1. The stored prev_hash must match what we expect
        if entry["prev_hash"] != expected_prev:
            return False, idx

        # 2. Re-compute the entry_hash and compare
        recomputed = compute_entry_hash(
            index=entry["index"],
            timestamp=entry["timestamp"],
            actor=entry["actor"],
            action=entry["action"],
            resource=entry["resource"],
            metadata=entry["metadata"] if isinstance(entry["metadata"], dict)
                     else json.loads(entry["metadata"]),
            prev_hash=entry["prev_hash"],
        )
        if recomputed != entry["entry_hash"]:
            return False, idx

        expected_prev = entry["entry_hash"]

    return True, None
