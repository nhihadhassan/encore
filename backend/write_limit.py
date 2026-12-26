"""The allowance for concert and album saves, importable from the core routes."""

from __future__ import annotations

from fastapi import Request

from backend.settings import commercial_enabled, legacy_auth_enabled


def limit_writes(request: Request) -> None:
    """Stop a runaway script from filling the database, without slowing ordinary use."""
    if commercial_enabled() and not legacy_auth_enabled():
        # Imported here because the limiter depends on routes that depend on these.
        from backend.encore_request_limits import reserve_request

        reserve_request(request, "write")
