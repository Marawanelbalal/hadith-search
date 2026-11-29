"""Validate locally generated JSON/JSONL files and load them into the application database."""
from research.ingest.service import KINDS, ingest

__all__ = ["KINDS", "ingest"]
