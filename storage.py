import os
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
    """Remove all objects inside the configured Supabase Storage bucket."""
    client = get_supabase()
    if client is None:
        raise RuntimeError("Supabase is not configured.")
    bucket = get_bucket_name()
    removed = 0
    # Recursively list top-level entries and folders
    entries = client.storage.from_(bucket).list() or []
    paths_to_delete: list[str] = []
    for entry in entries:
        name = entry.get("name")
        if not name:
            continue
        if entry.get("id") is None:
            # Folder prefix
            nested = client.storage.from_(bucket).list(name) or []
            for child in nested:
                cname = child.get("name")
                if cname:
                    paths_to_delete.append(f"{name}/{cname}")
        else:
            paths_to_delete.append(name)

    if paths_to_delete:
        client.storage.from_(bucket).remove(paths_to_delete)
        removed = len(paths_to_delete)
    return removed
