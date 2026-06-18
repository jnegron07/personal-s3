"""AWS SigV4 request signing verification."""
import hashlib
import hmac
import re
from datetime import datetime, timezone
from typing import Optional

from fastapi import HTTPException, Request, status

from app.config import REGION, SERVICE, load_credentials

_UNSIGNED_PAYLOAD = "UNSIGNED-PAYLOAD"
_SIGV4_RE = re.compile(
    r"AWS4-HMAC-SHA256 "
    r"Credential=(?P<access_key>[^/]+)/(?P<date>[^/]+)/(?P<region>[^/]+)/(?P<service>[^/]+)/aws4_request,\s*"
    r"SignedHeaders=(?P<signed_headers>[^,]+),\s*"
    r"Signature=(?P<signature>[a-f0-9]+)"
)


def _hmac_sha256(key: bytes, msg: str) -> bytes:
    return hmac.new(key, msg.encode("utf-8"), hashlib.sha256).digest()


def _derive_signing_key(secret: str, date_str: str, region: str, service: str) -> bytes:
    k_date = _hmac_sha256(f"AWS4{secret}".encode(), date_str)
    k_region = _hmac_sha256(k_date, region)
    k_service = _hmac_sha256(k_region, service)
    return _hmac_sha256(k_service, "aws4_request")


def _canonical_headers(signed_header_names: list[str], request: Request) -> str:
    lines = []
    for name in signed_header_names:
        value = request.headers.get(name, "")
        lines.append(f"{name}:{value.strip()}")
    return "\n".join(lines) + "\n"


async def _payload_hash(request: Request) -> str:
    # Always compute from body — never trust UNSIGNED-PAYLOAD to skip integrity check
    body = await request.body()
    return hashlib.sha256(body).hexdigest()


async def verify_sigv4(request: Request) -> str:
    """Validate AWS SigV4 signature. Returns access_key on success."""
    auth_header = request.headers.get("Authorization", "")
    m = _SIGV4_RE.match(auth_header)
    if not m:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Missing or malformed Authorization header")

    access_key = m["access_key"]
    date_str = m["date"]
    region = m["region"]
    service = m["service"]
    signed_headers_str = m["signed_headers"]
    provided_sig = m["signature"]

    credentials = load_credentials()
    secret = credentials.get(access_key)
    if not secret:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Unknown access key")

    signed_header_names = signed_headers_str.split(";")

    # Canonical request
    method = request.method
    uri = request.url.path or "/"
    query = request.url.query or ""
    canon_headers = _canonical_headers(signed_header_names, request)
    payload_hash = await _payload_hash(request)

    canonical_request = "\n".join([
        method,
        uri,
        query,
        canon_headers,
        signed_headers_str,
        payload_hash,
    ])

    # String to sign
    amz_date = request.headers.get("x-amz-date", "")
    if not amz_date:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Missing x-amz-date header")

    # Reject requests outside ±15-minute window (prevents replay attacks)
    try:
        req_time = datetime.strptime(amz_date, "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
    except ValueError:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Invalid x-amz-date format")
    if abs((datetime.now(timezone.utc) - req_time).total_seconds()) > 900:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Request timestamp too skewed")

    credential_scope = f"{date_str}/{region}/{service}/aws4_request"
    string_to_sign = "\n".join([
        "AWS4-HMAC-SHA256",
        amz_date,
        credential_scope,
        hashlib.sha256(canonical_request.encode()).hexdigest(),
    ])

    # Compute & compare
    signing_key = _derive_signing_key(secret, date_str, region, service)
    expected = hmac.new(signing_key, string_to_sign.encode(), hashlib.sha256).hexdigest()

    if not hmac.compare_digest(expected, provided_sig):
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Signature mismatch")

    return access_key
