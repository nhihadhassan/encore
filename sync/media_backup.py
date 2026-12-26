"""Incremental local copy of the photos and clips in object storage."""

from __future__ import annotations

import json
import re
from datetime import datetime, timedelta
from pathlib import Path

from sync.config import BackupConfig, atomic_write_text
from sync.keychain import read_secret

SECRET_SERVICE = "Encore Backup R2 Secret"
# A file removed from the bucket stays here this long, then goes too, so a
# deletion by its owner is not kept forever.
KEEP_DELETED = timedelta(days=30)
# Only the names Encore writes. Anything else never becomes a local path.
_KEY = re.compile(r"(photos|clips)/[0-9a-f]{32}\.(jpg|mp4)")


def r2_client(account_id: str, access_key_id: str, secret: str):
    import boto3
    from botocore.config import Config

    return boto3.client(
        "s3",
        endpoint_url=f"https://{account_id}.r2.cloudflarestorage.com",
        region_name="auto",
        aws_access_key_id=access_key_id,
        aws_secret_access_key=secret,
        config=Config(
            signature_version="s3v4",
            request_checksum_calculation="when_required",
            response_checksum_validation="when_required",
        ),
    )


def list_media(client, bucket: str) -> dict[str, int]:
    pages = client.get_paginator("list_objects_v2").paginate(Bucket=bucket)
    return {
        item["Key"]: item["Size"]
        for page in pages
        for item in page.get("Contents", [])
        if _KEY.fullmatch(item["Key"])
    }


def backup_media(
    config: BackupConfig, directory: Path, *, now: datetime, client=None
) -> dict[str, int]:
    client = client or r2_client(
        config.r2_account_id, config.r2_access_key_id, read_secret(SECRET_SERVICE)
    )
    remote = list_media(client, config.r2_bucket)
    directory.mkdir(parents=True, exist_ok=True)
    directory.chmod(0o700)
    downloaded = 0
    for key, size in remote.items():
        target = directory / key
        if target.is_file() and target.stat().st_size == size:
            continue
        target.parent.mkdir(mode=0o700, exist_ok=True)
        partial = target.with_name(f"{target.name}.partial")
        try:
            partial.touch(mode=0o600)
            client.download_file(config.r2_bucket, key, str(partial))
            if partial.stat().st_size != size:
                raise RuntimeError("A media file arrived incomplete")
            partial.chmod(0o600)
            partial.replace(target)
        finally:
            partial.unlink(missing_ok=True)
        downloaded += 1
    removed = _prune(directory, set(remote), now)
    return {"files": len(remote), "downloaded": downloaded, "removed": removed}


def _prune(directory: Path, remote: set[str], now: datetime) -> int:
    # An empty listing is more likely a wrong bucket or account than a real
    # mass deletion, so it never removes anything.
    if not remote:
        return 0
    record = directory / "deleted.json"
    missing = json.loads(record.read_text(encoding="utf-8")) if record.is_file() else {}
    local = {
        path.relative_to(directory).as_posix()
        for path in directory.glob("*/*")
        if _KEY.fullmatch(path.relative_to(directory).as_posix())
    }
    missing = {key: missing.get(key, now.isoformat()) for key in local - remote}
    removed = 0
    for key, since in list(missing.items()):
        if now - datetime.fromisoformat(since) >= KEEP_DELETED:
            (directory / key).unlink()
            del missing[key]
            removed += 1
    atomic_write_text(record, json.dumps(missing, indent=2, sort_keys=True) + "\n")
    return removed
