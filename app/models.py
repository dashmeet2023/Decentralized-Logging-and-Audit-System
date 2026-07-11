"""
Pydantic models for request/response schemas.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Request schemas
# ---------------------------------------------------------------------------

class LogEntryCreate(BaseModel):
    """Payload for POST /logs."""
    actor: str = Field(..., description="Identity that performed the action (user/service/system).")
    action: str = Field(..., description="What was done, e.g. 'CREATE', 'DELETE', 'UPDATE'.")
    resource: str = Field(..., description="Resource identifier (e.g. 'document:42').")
    metadata: dict[str, Any] = Field(default_factory=dict, description="Arbitrary key-value context.")


# ---------------------------------------------------------------------------
# Response schemas
# ---------------------------------------------------------------------------

class LogEntry(BaseModel):
    """A single immutable audit log entry returned by the API."""
    index: int = Field(..., description="Zero-based sequential position in the chain.")
    timestamp: str = Field(..., description="ISO-8601 UTC timestamp of insertion.")
    actor: str
    action: str
    resource: str
    metadata: dict[str, Any]
    prev_hash: str = Field(..., description="SHA-256 hash of the preceding entry.")
    entry_hash: str = Field(..., description="SHA-256 hash of this entry's canonical representation.")

    model_config = {"from_attributes": True}


class LogListResponse(BaseModel):
    """Paginated list of log entries."""
    total: int
    page: int
    page_size: int
    items: list[LogEntry]


class NodeVerificationResult(BaseModel):
    """Per-node result of an integrity check."""
    node_id: int
    path: str
    valid: bool
    total_entries: int
    first_broken_index: Optional[int] = None
    error: Optional[str] = None


class VerifyResponse(BaseModel):
    """Response for GET /logs/verify."""
    all_nodes_valid: bool
    nodes_in_agreement: bool
    node_results: list[NodeVerificationResult]
    timestamp: str


class StatusResponse(BaseModel):
    """Response for GET /logs/status."""
    status: str
    node_count: int
    last_integrity_check: Optional[str] = None
    last_check_passed: Optional[bool] = None
    uptime_seconds: float
    total_entries: Optional[int] = None
