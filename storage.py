import os
from collections import deque
from typing import Any

from db import get_supabase


def get_bucket_name() -> str:
    return os.environ.get("SUPABASE_BUCKET", "").strip() or "wrapped2026"


def create_signed_upload_url(object_path: str) -> dict[str, Any]:
    """Mint a short-lived Supabase Signed Upload URL for direct browser PUT uploads."""
    client = get_supabase()
    if client is None:
        raise RuntimeError("Supabase is not configured.")
    bucket = get_bucket_name()
    result = client.storage.from_(bucket).create_signed_upload_url(object_path)
    public_url = client.storage.from_(bucket).get_public_url(object_path)
    return {
        "signed_url": result.get("signed_url") or result.get("signedUrl"),
        "token": result.get("token"),
        "path": object_path,
        "public_url": public_url,
    }


def wipe_all_storage_objects() -> int:
    """Recursively remove all objects at any folder depth inside the configured Supabase Storage bucket."""
    client = get_supabase()
    if client is None:
        raise RuntimeError("Supabase is not configured.")
    bucket_api = client.storage.from_(get_bucket_name())

    paths_to_delete: list[str] = []
    queue: deque[str] = deque([""])

    while queue:
        prefix = queue.popleft()
        entries = (bucket_api.list(prefix) if prefix else bucket_api.list()) or []
        for entry in entries:
            name = entry.get("name")
            if not name:
                continue
            full_path = f"{prefix}/{name}" if prefix else name
            if entry.get("id") is None:
                queue.append(full_path)
            else:
                paths_to_delete.append(full_path)

    for i in range(0, len(paths_to_delete), 100):
        bucket_api.remove(paths_to_delete[i : i + 100])
    return len(paths_to_delete)
