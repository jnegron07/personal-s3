"""S3-compatible REST API routes."""
import re
from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import StreamingResponse

from app.auth import verify_sigv4
from app.storage import (
    create_bucket, delete_bucket, delete_object, get_object,
    list_buckets, list_objects, put_object,
)

router = APIRouter()

Auth = Annotated[str, Depends(verify_sigv4)]

_VALID_BUCKET = re.compile(r"^[a-z0-9][a-z0-9\-]{1,61}[a-z0-9]$")


def _xml(tag: str, content: str) -> Response:
    return Response(content=f'<?xml version="1.0" encoding="UTF-8"?>{content}', media_type="application/xml")


def _guard_key(key: str) -> None:
    if ".." in key.split("/"):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="InvalidKey")


# ── Bucket operations ────────────────────────────────────────────────────────

@router.get("/")
async def list_all_buckets(access_key: Auth):
    buckets = list_buckets()
    items = "".join(
        f"<Bucket><Name>{b['name']}</Name>"
        f"<CreationDate>{datetime.fromtimestamp(b['creation_date'], tz=timezone.utc).isoformat()}</CreationDate></Bucket>"
        for b in buckets
    )
    return _xml("ListAllMyBucketsResult",
        f"<ListAllMyBucketsResult>"
        f"<Owner><ID>{access_key}</ID></Owner>"
        f"<Buckets>{items}</Buckets>"
        f"</ListAllMyBucketsResult>"
    )


@router.put("/{bucket}")
async def create_bucket_route(bucket: str, access_key: Auth):
    if not _VALID_BUCKET.match(bucket):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Invalid bucket name")
    create_bucket(bucket)
    return Response(status_code=status.HTTP_200_OK)


@router.delete("/{bucket}")
async def delete_bucket_route(bucket: str, access_key: Auth):
    try:
        delete_bucket(bucket)
    except FileNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="NoSuchBucket")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{bucket}")
async def list_objects_route(bucket: str, access_key: Auth, prefix: str = ""):
    try:
        objects = list_objects(bucket, prefix)
    except FileNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="NoSuchBucket")
    items = "".join(
        f"<Contents>"
        f"<Key>{o['key']}</Key>"
        f"<Size>{o['size']}</Size>"
        f"<ETag>{o['etag']}</ETag>"
        f"<LastModified>{datetime.fromtimestamp(o['last_modified'], tz=timezone.utc).isoformat()}</LastModified>"
        f"</Contents>"
        for o in objects
    )
    return _xml("ListBucketResult",
        f"<ListBucketResult>"
        f"<Name>{bucket}</Name>"
        f"<Prefix>{prefix}</Prefix>"
        f"<KeyCount>{len(objects)}</KeyCount>"
        f"{items}"
        f"</ListBucketResult>"
    )


# ── Object operations ────────────────────────────────────────────────────────

@router.put("/{bucket}/{key:path}")
async def put_object_route(bucket: str, key: str, request: Request, access_key: Auth):
    if not key:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Key cannot be empty")
    _guard_key(key)
    content_type = request.headers.get("content-type", "application/octet-stream")
    body = await request.body()
    try:
        etag = put_object(bucket, key, body, content_type)
    except (FileNotFoundError, ValueError):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="InvalidKey")
    return Response(status_code=status.HTTP_200_OK, headers={"ETag": etag})


@router.get("/{bucket}/{key:path}")
async def get_object_route(bucket: str, key: str, access_key: Auth):
    _guard_key(key)
    try:
        data, content_type = get_object(bucket, key)
    except FileNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="NoSuchKey")
    except ValueError:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="InvalidKey")

    def _stream():
        chunk = 65536
        for i in range(0, len(data), chunk):
            yield data[i:i + chunk]

    return StreamingResponse(_stream(), media_type=content_type)


@router.delete("/{bucket}/{key:path}")
async def delete_object_route(bucket: str, key: str, access_key: Auth):
    _guard_key(key)
    try:
        delete_object(bucket, key)
    except FileNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="NoSuchKey")
    except ValueError:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="InvalidKey")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
