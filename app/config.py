"""
Configuration for the Decentralized Audit Logging Service.
"""
import os
from pathlib import Path

# Base data directory for storage nodes
BASE_DIR = Path(os.getenv("AUDIT_DATA_DIR", "data"))

# Storage node paths (3 independent nodes simulating decentralization)
NODE_PATHS = [
    BASE_DIR / "node_0" / "audit.db",
    BASE_DIR / "node_1" / "audit.db",
    BASE_DIR / "node_2" / "audit.db",
]

# Number of storage nodes
NUM_NODES = len(NODE_PATHS)

# Genesis hash (the "previous hash" of the very first log entry)
GENESIS_HASH = "0" * 64

# Background validator interval in seconds
INTEGRITY_CHECK_INTERVAL_SECONDS = 60

# Pagination defaults
DEFAULT_PAGE_SIZE = 50
MAX_PAGE_SIZE = 500
