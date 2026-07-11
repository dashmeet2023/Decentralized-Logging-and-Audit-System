"""
FastAPI router – all /logs endpoints.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, HTTPException, Query

from app import scheduler as sched
from app.config import DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE, NUM_NODES
from app.models import (
    LogEntry,
    LogEntryCreate,
    LogListResponse,
    StatusResponse,
    VerifyResponse,
)
from app.registry import (
    append_entry,
    get_entry,
    get_nodes,
    list_entries,
    nodes_in_agreement,
    verify_all_nodes,
)

router = APIRouter(prefix="/logs", tags=["Audit Logs"])

_service_start_time = datetime.now(timezone.utc)


# ---------------------------------------------------------------------------
# POST /logs — append entry
# ---------------------------------------------------------------------------

@router.post(
    "",
    response_model=LogEntry,
    status_code=201,
    summary="Append a new audit log entry",
    description=(
        "Creates a new tamper-evident log entry linked to the previous entry "
        "via SHA-256 hash chain.  The entry is written to all storage nodes in parallel."
    ),
)
async def create_log_entry(payload: LogEntryCreate) -> LogEntry:
    entry = await append_entry(payload)
    return LogEntry(**entry)


# ---------------------------------------------------------------------------
# GET /logs — list with pagination + filtering
# ---------------------------------------------------------------------------

@router.get(
    "",
    response_model=LogListResponse,
    summary="List audit log entries",
    description="Returns a paginated, optionally filtered list of audit log entries.",
)
def list_log_entries(
    page: int = Query(1, ge=1, description="Page number (1-based)."),
    page_size: int = Query(DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE, description="Entries per page."),
    actor: Optional[str] = Query(None, description="Filter by actor identity."),
    action: Optional[str] = Query(None, description="Filter by action type."),
) -> LogListResponse:
    items, total = list_entries(page=page, page_size=page_size, actor=actor, action=action)
    return LogListResponse(
        total=total,
        page=page,
        page_size=page_size,
        items=[LogEntry(**e) for e in items],
    )


# ---------------------------------------------------------------------------
# GET /logs/verify — integrity check (must be declared BEFORE /{index})
# ---------------------------------------------------------------------------

@router.get(
    "/verify",
    response_model=VerifyResponse,
    summary="Verify hash-chain integrity across all nodes",
    description=(
        "Re-validates the full hash chain on every storage node and checks "
        "cross-node agreement.  Any tampered, edited, deleted, or reordered "
        "entry will be detected and reported with its index."
    ),
)
def verify_integrity() -> VerifyResponse:
    results = verify_all_nodes()
    all_valid = all(r.valid for r in results)
    agreement = nodes_in_agreement(results)
    return VerifyResponse(
        all_nodes_valid=all_valid,
        nodes_in_agreement=agreement,
        node_results=results,
        timestamp=datetime.now(timezone.utc).isoformat(),
    )


# ---------------------------------------------------------------------------
# GET /logs/status — health / last check status
# ---------------------------------------------------------------------------

@router.get(
    "/status",
    response_model=StatusResponse,
    summary="Service health and last integrity check status",
)
def get_status() -> StatusResponse:
    nodes = get_nodes()
    total: Optional[int] = None
    try:
        total = nodes[0].count() if nodes else None
    except Exception:  # noqa: BLE001
        pass

    uptime = (datetime.now(timezone.utc) - _service_start_time).total_seconds()

    return StatusResponse(
        status="ok",
        node_count=NUM_NODES,
        last_integrity_check=sched.last_check_timestamp,
        last_check_passed=sched.last_check_passed,
        uptime_seconds=uptime,
        total_entries=total,
    )


# ---------------------------------------------------------------------------
# GET /logs/{index} — single entry
# ---------------------------------------------------------------------------

@router.get(
    "/{index}",
    response_model=LogEntry,
    summary="Fetch a single log entry by chain index",
)
def get_log_entry(index: int) -> LogEntry:
    entry = get_entry(index)
    if entry is None:
        raise HTTPException(status_code=404, detail=f"Log entry with index {index} not found.")
    return LogEntry(**entry)
