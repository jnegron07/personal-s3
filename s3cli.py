#!/usr/bin/env python3
"""Minimal CLI client for Personal S3 — mirrors `aws s3` ergonomics."""
import argparse
import hashlib
import hmac
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError

ENDPOINT = os.getenv("S3_ENDPOINT", "http://localhost:8000")
ACCESS_KEY = os.getenv("AWS_ACCESS_KEY_ID", "AKIAIOSFODNN7EXAMPLE")
SECRET_KEY = os.getenv("AWS_SECRET_ACCESS_KEY", "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY")
REGION = os.getenv("AWS_REGION", "us-east-1")
SERVICE = "s3"


def _hmac(key: bytes, msg: str) -> bytes:
    return hmac.new(key, msg.encode(), hashlib.sha256).digest()


def _sign(method: str, path: str, body: bytes = b"", query: str = "") -> dict:
    now = datetime.now(tz=timezone.utc)
    amz_date = now.strftime("%Y%m%dT%H%M%SZ")
    date_str = now.strftime("%Y%m%d")
    payload_hash = hashlib.sha256(body).hexdigest()

    headers_to_sign = {"host": ENDPOINT.split("://")[1], "x-amz-date": amz_date, "x-amz-content-sha256": payload_hash}
    signed_headers = ";".join(sorted(headers_to_sign))
    canon_headers = "".join(f"{k}:{v}\n" for k, v in sorted(headers_to_sign.items()))

    canon_request = "\n".join([method, path, query, canon_headers, signed_headers, payload_hash])
    scope = f"{date_str}/{REGION}/{SERVICE}/aws4_request"
    string_to_sign = "\n".join(["AWS4-HMAC-SHA256", amz_date, scope, hashlib.sha256(canon_request.encode()).hexdigest()])

    k_date = _hmac(f"AWS4{SECRET_KEY}".encode(), date_str)
    k_region = _hmac(k_date, REGION)
    k_service = _hmac(k_region, SERVICE)
    signing_key = _hmac(k_service, "aws4_request")
    sig = hmac.new(signing_key, string_to_sign.encode(), hashlib.sha256).hexdigest()

    auth = f"AWS4-HMAC-SHA256 Credential={ACCESS_KEY}/{scope}, SignedHeaders={signed_headers}, Signature={sig}"
    return {"Authorization": auth, "x-amz-date": amz_date, "x-amz-content-sha256": payload_hash}


def _req(method: str, path: str, body: bytes = b"", query: str = "") -> tuple[int, bytes]:
    url = f"{ENDPOINT}{path}"
    if query:
        url += f"?{query}"
    headers = _sign(method, path, body, query)
    if body:
        headers["Content-Length"] = str(len(body))
    req = Request(url, data=body or None, headers=headers, method=method)
    try:
        with urlopen(req) as r:
            return r.status, r.read()
    except HTTPError as e:
        return e.code, e.read()


# ── Commands ─────────────────────────────────────────────────────────────────

def cmd_ls(args):
    if args.path:
        bucket = args.path.lstrip("s3://").split("/")[0]
        status, body = _req("GET", f"/{bucket}")
    else:
        status, body = _req("GET", "/")
    if status == 200:
        print(body.decode())
    else:
        print(f"Error {status}: {body.decode()}", file=sys.stderr)
        sys.exit(1)


def cmd_mb(args):
    bucket = args.bucket.lstrip("s3://")
    status, body = _req("PUT", f"/{bucket}")
    if status == 200:
        print(f"make_bucket: {bucket}")
    else:
        print(f"Error {status}: {body.decode()}", file=sys.stderr)
        sys.exit(1)


def cmd_put(args):
    src = Path(args.src)
    if not src.exists():
        print(f"File not found: {src}", file=sys.stderr)
        sys.exit(1)
    parts = args.dest.lstrip("s3://").split("/", 1)
    bucket, key = parts[0], parts[1] if len(parts) > 1 else src.name
    body = src.read_bytes()
    status, resp = _req("PUT", f"/{bucket}/{key}", body)
    if status == 200:
        print(f"upload: {src} -> s3://{bucket}/{key}")
    else:
        print(f"Error {status}: {resp.decode()}", file=sys.stderr)
        sys.exit(1)


def cmd_get(args):
    parts = args.src.lstrip("s3://").split("/", 1)
    bucket, key = parts[0], parts[1]
    dest = Path(args.dest) if args.dest else Path(key).name
    status, body = _req("GET", f"/{bucket}/{key}")
    if status == 200:
        dest.write_bytes(body)
        print(f"download: s3://{bucket}/{key} -> {dest}")
    else:
        print(f"Error {status}: {body.decode()}", file=sys.stderr)
        sys.exit(1)


def cmd_rm(args):
    parts = args.path.lstrip("s3://").split("/", 1)
    bucket, key = parts[0], parts[1]
    status, _ = _req("DELETE", f"/{bucket}/{key}")
    if status == 204:
        print(f"delete: s3://{bucket}/{key}")
    else:
        print(f"Error {status}", file=sys.stderr)
        sys.exit(1)


def main():
    p = argparse.ArgumentParser(prog="s3cli", description="Personal S3 CLI")
    sub = p.add_subparsers(dest="cmd", required=True)

    ls = sub.add_parser("ls", help="List buckets or objects")
    ls.add_argument("path", nargs="?", help="s3://bucket or empty for all buckets")

    mb = sub.add_parser("mb", help="Create bucket")
    mb.add_argument("bucket", help="s3://bucket-name")

    put = sub.add_parser("put", help="Upload file")
    put.add_argument("src")
    put.add_argument("dest", help="s3://bucket/key")

    get = sub.add_parser("get", help="Download file")
    get.add_argument("src", help="s3://bucket/key")
    get.add_argument("dest", nargs="?", help="local path (default: filename)")

    rm = sub.add_parser("rm", help="Delete object")
    rm.add_argument("path", help="s3://bucket/key")

    args = p.parse_args()
    {"ls": cmd_ls, "mb": cmd_mb, "put": cmd_put, "get": cmd_get, "rm": cmd_rm}[args.cmd](args)


if __name__ == "__main__":
    main()
