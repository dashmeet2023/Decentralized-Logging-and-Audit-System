"""
Unit tests for hash computation and chain validation logic.

Covers:
 1. Hash determinism – same inputs always produce the same hash.
 2. Hash sensitivity – changing any field changes the hash.
 3. Valid chain validation passes.
 4. Tampered entry_hash is detected.
 5. Tampered field (actor) is detected.
 6. Broken prev_hash link is detected.
 7. Reordered entries are detected.
 8. Empty chain is valid.
 9. Single-entry chain is valid.
10. Genesis hash mismatch is detected.
"""
from __future__ import annotations

import copy
import json

import pytest

from app.chain import compute_entry_hash, validate_chain
from app.config import GENESIS_HASH


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

def _make_entry(
    index: int,
    actor: str = "alice",
    action: str = "CREATE",
    resource: str = "doc:1",
    metadata: dict | None = None,
    prev_hash: str = GENESIS_HASH,
    timestamp: str = "2024-01-01T00:00:00+00:00",
) -> dict:
    meta = metadata or {}
    entry_hash = compute_entry_hash(
        index=index,
        timestamp=timestamp,
        actor=actor,
        action=action,
        resource=resource,
        metadata=meta,
        prev_hash=prev_hash,
    )
    return {
        "index": index,
        "timestamp": timestamp,
        "actor": actor,
        "action": action,
        "resource": resource,
        "metadata": meta,
        "prev_hash": prev_hash,
        "entry_hash": entry_hash,
    }


def _build_chain(n: int) -> list[dict]:
    """Build a valid chain of *n* entries."""
    chain: list[dict] = []
    prev = GENESIS_HASH
    for i in range(n):
        entry = _make_entry(
            index=i,
            actor=f"user_{i}",
            action="ACTION",
            resource=f"res:{i}",
            metadata={"seq": i},
            prev_hash=prev,
            timestamp=f"2024-01-01T00:{i:02d}:00+00:00",
        )
        chain.append(entry)
        prev = entry["entry_hash"]
    return chain


# ---------------------------------------------------------------------------
# 1. Hash determinism
# ---------------------------------------------------------------------------

class TestHashDeterminism:
    def test_same_inputs_same_hash(self):
        h1 = compute_entry_hash(0, "2024-01-01T00:00:00+00:00", "alice", "CREATE", "doc:1", {}, GENESIS_HASH)
        h2 = compute_entry_hash(0, "2024-01-01T00:00:00+00:00", "alice", "CREATE", "doc:1", {}, GENESIS_HASH)
        assert h1 == h2

    def test_hash_is_64_hex_chars(self):
        h = compute_entry_hash(0, "2024-01-01T00:00:00+00:00", "alice", "CREATE", "doc:1", {}, GENESIS_HASH)
        assert len(h) == 64
        assert all(c in "0123456789abcdef" for c in h)

    def test_metadata_key_order_irrelevant(self):
        """Metadata with different key insertion order should hash identically."""
        meta1 = {"b": 2, "a": 1}
        meta2 = {"a": 1, "b": 2}
        h1 = compute_entry_hash(0, "ts", "alice", "CREATE", "doc", meta1, GENESIS_HASH)
        h2 = compute_entry_hash(0, "ts", "alice", "CREATE", "doc", meta2, GENESIS_HASH)
        assert h1 == h2


# ---------------------------------------------------------------------------
# 2. Hash sensitivity
# ---------------------------------------------------------------------------

class TestHashSensitivity:
    _base_kwargs = dict(
        index=0,
        timestamp="2024-01-01T00:00:00+00:00",
        actor="alice",
        action="CREATE",
        resource="doc:1",
        metadata={"x": 1},
        prev_hash=GENESIS_HASH,
    )

    def _hash(self, **overrides):
        kw = {**self._base_kwargs, **overrides}
        return compute_entry_hash(**kw)

    def test_index_change(self):
        assert self._hash() != self._hash(index=1)

    def test_timestamp_change(self):
        assert self._hash() != self._hash(timestamp="2024-06-01T00:00:00+00:00")

    def test_actor_change(self):
        assert self._hash() != self._hash(actor="bob")

    def test_action_change(self):
        assert self._hash() != self._hash(action="DELETE")

    def test_resource_change(self):
        assert self._hash() != self._hash(resource="doc:99")

    def test_metadata_change(self):
        assert self._hash() != self._hash(metadata={"x": 2})

    def test_prev_hash_change(self):
        assert self._hash() != self._hash(prev_hash="a" * 64)


# ---------------------------------------------------------------------------
# 3. Valid chain passes
# ---------------------------------------------------------------------------

class TestValidChain:
    def test_empty_chain(self):
        valid, broken = validate_chain([], GENESIS_HASH)
        assert valid is True
        assert broken is None

    def test_single_entry(self):
        chain = _build_chain(1)
        valid, broken = validate_chain(chain, GENESIS_HASH)
        assert valid is True
        assert broken is None

    def test_multi_entry_chain(self):
        chain = _build_chain(10)
        valid, broken = validate_chain(chain, GENESIS_HASH)
        assert valid is True
        assert broken is None


# ---------------------------------------------------------------------------
# 4. Tampered entry_hash detected
# ---------------------------------------------------------------------------

class TestTamperedEntryHash:
    def test_modified_entry_hash(self):
        chain = _build_chain(5)
        chain[2]["entry_hash"] = "deadbeef" * 8  # corrupt the stored hash
        valid, broken = validate_chain(chain, GENESIS_HASH)
        assert valid is False
        # The break is detected at index 2 (bad entry_hash) or at index 3
        # (its prev_hash no longer matches).  Either way broken <= 3.
        assert broken is not None
        assert broken <= 3


# ---------------------------------------------------------------------------
# 5. Tampered field (actor) detected
# ---------------------------------------------------------------------------

class TestTamperedField:
    def test_actor_edited_in_place(self):
        chain = _build_chain(5)
        # Silently edit the actor of entry 1 without recomputing the hash
        chain[1]["actor"] = "EVIL_ACTOR"
        valid, broken = validate_chain(chain, GENESIS_HASH)
        assert valid is False
        assert broken == 1

    def test_metadata_edited_in_place(self):
        chain = _build_chain(3)
        chain[0]["metadata"]["injected"] = "pwned"
        valid, broken = validate_chain(chain, GENESIS_HASH)
        assert valid is False
        assert broken == 0


# ---------------------------------------------------------------------------
# 6. Broken prev_hash link detected
# ---------------------------------------------------------------------------

class TestBrokenPrevHash:
    def test_prev_hash_overwritten(self):
        chain = _build_chain(4)
        chain[2]["prev_hash"] = "0" * 64  # point back to genesis incorrectly
        valid, broken = validate_chain(chain, GENESIS_HASH)
        assert valid is False
        assert broken == 2

    def test_genesis_hash_mismatch(self):
        chain = _build_chain(3)
        # Validate against a *different* genesis – first entry's prev_hash won't match
        wrong_genesis = "f" * 64
        valid, broken = validate_chain(chain, wrong_genesis)
        assert valid is False
        assert broken == 0


# ---------------------------------------------------------------------------
# 7. Reordered entries detected
# ---------------------------------------------------------------------------

class TestReorderedEntries:
    def test_swap_two_entries(self):
        chain = _build_chain(5)
        # Swap entries 1 and 2 – the prev_hash chain is now broken
        chain[1], chain[2] = chain[2], chain[1]
        valid, broken = validate_chain(chain, GENESIS_HASH)
        assert valid is False
        assert broken is not None

    def test_entry_inserted_at_wrong_position(self):
        chain_a = _build_chain(3)
        chain_b = _build_chain(3)
        # Splice an entry from chain_b into chain_a
        chain_a.insert(1, chain_b[1])
        valid, broken = validate_chain(chain_a, GENESIS_HASH)
        assert valid is False
        assert broken is not None

    def test_deleted_entry_detected(self):
        chain = _build_chain(5)
        # Remove entry at index 2 – entry 3's prev_hash no longer links correctly
        del chain[2]
        valid, broken = validate_chain(chain, GENESIS_HASH)
        assert valid is False
        assert broken is not None
