"""Filesystem-backed object storage."""
import hashlib
import shutil
from pathlib import Path
from typing import Generator

from app.config import STORAGE_ROOT


def _bucket_path(bucket: str) -> Path:
    return STORAGE_ROOT / bucket


def _object_path(bucket: str, key: str) -> Path:
    base = _bucket_path(bucket).resolve()
    candidate = (base / key).resolve()
    # Reject any path that escapes the bucket directory
    if not str(candidate).startswith(str(base) + "/") and candidate != base:
        raise ValueError("Path traversal detected")
    return candidate


def list_buckets() -> list[dict]:
    STORAGE_ROOT.mkdir(parents=True, exist_ok=True)
    return [
        {"name": p.name, "creation_date": p.stat().st_ctime}
        for p in sorted(STORAGE_ROOT.iterdir())
        if p.is_dir()
    ]


def create_bucket(bucket: str) -> None:
    _bucket_path(bucket).mkdir(parents=True, exist_ok=True)


def delete_bucket(bucket: str) -> None:
    path = _bucket_path(bucket)
    if not path.exists():
        raise FileNotFoundError(bucket)
    shutil.rmtree(path)


def list_objects(bucket: str, prefix: str = "") -> list[dict]:
    base = _bucket_path(bucket)
    if not base.exists():
        raise FileNotFoundError(bucket)
    result = []
    for p in sorted(base.rglob("*")):
        if p.is_file():
            key = p.relative_to(base).as_posix()
            if key.startswith(prefix):
                stat = p.stat()
                result.append({
                    "key": key,
                    "size": stat.st_size,
                    "last_modified": stat.st_mtime,
                    "etag": _etag(p),
                })
    return result


def put_object(bucket: str, key: str, data: bytes, content_type: str = "application/octet-stream") -> str:
    dest = _object_path(bucket, key)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    return _etag(dest)


def get_object(bucket: str, key: str) -> tuple[bytes, str]:
    """Returns (data, content_type)."""
    path = _object_path(bucket, key)
    if not path.exists():
        raise FileNotFoundError(f"{bucket}/{key}")
    # Naive content-type from extension
    ext = path.suffix.lower()
    ct_map = {
        ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png",
        ".gif": "image/gif", ".pdf": "application/pdf", ".txt": "text/plain",
        ".html": "text/html", ".json": "application/json", ".xml": "application/xml",
        ".zip": "application/zip", ".mp4": "video/mp4",
    }
    content_type = ct_map.get(ext, "application/octet-stream")
    return path.read_bytes(), content_type


def delete_object(bucket: str, key: str) -> None:
    path = _object_path(bucket, key)
    if not path.exists():
        raise FileNotFoundError(f"{bucket}/{key}")
    path.unlink()
    # Remove empty parent dirs up to bucket root
    bucket_root = _bucket_path(bucket)
    parent = path.parent
    while parent != bucket_root and parent.exists() and not any(parent.iterdir()):
        parent.rmdir()
        parent = parent.parent


def _etag(path: Path) -> str:
    md5 = hashlib.md5(path.read_bytes()).hexdigest()
    return f'"{md5}"'
