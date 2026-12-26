"""Full copy of the Neon database, so recovery covers every account.

The library backup holds one library. This holds every table, using pg_dump's
custom format. Photos and videos live in object storage and are not part of it.
"""

from __future__ import annotations

import argparse
import glob
import os
import re
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

RETENTION = 14
# Neon adds this column setting to its dumps; other PostgreSQL servers reject
# the table that carries it.
_NEON_ONLY = re.compile(rb"ALTER TABLE .* ALTER COLUMN .* SET \(pg_attver=\d+\);\s*")
_SEARCH = (
    "/Library/PostgreSQL/*/bin",
    "/opt/homebrew/opt/libpq/bin",
    "/opt/homebrew/opt/postgresql@*/bin",
    "/usr/local/opt/libpq/bin",
)


def find_pg_tool(name: str, directory: str = "") -> str:
    """Locate a PostgreSQL client tool; launchd runs with a minimal PATH."""
    if directory:
        candidates = [str(Path(directory) / name)]
    else:
        found = [path for pattern in _SEARCH for path in glob.glob(f"{pattern}/{name}")]
        # Newest version first: pg_dump refuses servers newer than itself.
        found.sort(key=_version_of, reverse=True)
        candidates = [*found, shutil.which(name) or ""]
    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            return candidate
    raise FileNotFoundError(f"{name} was not found. Set pg_bin_dir in the backup config.")


def _version_of(path: str) -> int:
    digits = "".join(c if c.isdigit() else " " for c in str(Path(path).parent.parent)).split()
    return int(digits[-1]) if digits else 0


def connection_environment(database_url: str) -> dict[str, str]:
    """Pass the connection through the environment so no password reaches argv."""
    parts = urlsplit(database_url)
    if parts.scheme not in {"postgres", "postgresql"} or not parts.hostname:
        raise ValueError("database_url must be a postgresql:// URL")
    # Neon's pooled host is for short transactions; dumps use the direct one.
    host = parts.hostname.replace("-pooler.", ".", 1)
    query = {key: values[-1] for key, values in parse_qs(parts.query).items()}
    values = {
        "PGHOST": host,
        "PGPORT": str(parts.port or 5432),
        "PGUSER": unquote(parts.username or ""),
        "PGPASSWORD": unquote(parts.password or ""),
        "PGDATABASE": unquote(parts.path.lstrip("/")),
        "PGSSLMODE": query.get("sslmode", ""),
        "PGCHANNELBINDING": query.get("channel_binding", ""),
    }
    environment = {key: value for key, value in os.environ.items() if not key.startswith("PG")}
    environment.update({key: value for key, value in values.items() if value})
    return environment


def dump_database(
    database_url: str,
    directory: Path,
    *,
    now: datetime,
    pg_bin_dir: str = "",
    retain: int = RETENTION,
) -> Path:
    """Write one verified dump, then drop the oldest beyond ``retain``."""
    pg_dump = find_pg_tool("pg_dump", pg_bin_dir)
    pg_restore = find_pg_tool("pg_restore", pg_bin_dir)
    directory.mkdir(parents=True, exist_ok=True)
    directory.chmod(0o700)
    target = directory / f"encore-{now:%Y%m%d-%H%M%S}.dump"
    partial = target.with_suffix(".partial")
    try:
        partial.touch(mode=0o600)
        subprocess.run(
            [pg_dump, "--format=custom", "--no-owner", "--file", str(partial)],
            env=connection_environment(database_url),
            check=True,
            capture_output=True,
            timeout=900,
        )
        # Listing the archive fails on a truncated or unreadable file.
        subprocess.run(
            [pg_restore, "--list", str(partial)], check=True, capture_output=True, timeout=300
        )
        partial.replace(target)
    finally:
        partial.unlink(missing_ok=True)
    for stale in sorted(directory.glob("encore-*.dump"), reverse=True)[retain:]:
        stale.unlink()
    return target


def export_sql(dump: Path, target: Path, *, pg_bin_dir: str = "") -> Path:
    """Turn a dump into plain SQL that loads into any PostgreSQL server."""
    pg_restore = find_pg_tool("pg_restore", pg_bin_dir)
    command = [pg_restore, "--no-owner", "--file", "-", str(dump)]
    target.touch(mode=0o600)
    with target.open("wb") as handle, subprocess.Popen(command, stdout=subprocess.PIPE) as process:
        for line in process.stdout:
            if not _NEON_ONLY.fullmatch(line):
                handle.write(line)
    if process.returncode:
        raise subprocess.CalledProcessError(process.returncode, command)
    return target


def main() -> None:
    parser = argparse.ArgumentParser(description="Turn a database dump into portable SQL.")
    parser.add_argument("dump", type=Path)
    parser.add_argument("target", type=Path)
    args = parser.parse_args()
    export_sql(args.dump, args.target)


if __name__ == "__main__":
    main()
