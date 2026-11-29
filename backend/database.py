"""Compatibility shim: application-database helpers now live in core.db.

Tables are created by migrations (core/migrate.py), not at request time.
"""
from core.db import connect as get_db, now_iso

__all__ = ["get_db", "now_iso"]
