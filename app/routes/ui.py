"""Web browser UI — no auth required (read-only browse + download)."""
from datetime import datetime, timezone
from html import escape
from pathlib import Path

from fastapi import APIRouter, HTTPException, status
from fastapi.responses import HTMLResponse, StreamingResponse

from app.storage import get_object, list_buckets, list_objects

router = APIRouter(prefix="/browse")


def _fmt_size(n: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"


def _fmt_date(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


_CSS = """
* { box-sizing: border-box; margin: 0; padding: 0; }
body { font-family: system-ui, sans-serif; background: #0f172a; color: #e2e8f0; }
header { background: #1e293b; border-bottom: 1px solid #334155; padding: 16px 32px;
         display: flex; align-items: center; gap: 12px; }
header h1 { font-size: 1.25rem; color: #f8fafc; }
header span.logo { font-size: 1.5rem; }
main { max-width: 960px; margin: 32px auto; padding: 0 24px; }
h2 { font-size: 1rem; color: #94a3b8; margin-bottom: 12px; letter-spacing: .05em; text-transform: uppercase; }
.card { background: #1e293b; border: 1px solid #334155; border-radius: 8px; overflow: hidden; margin-bottom: 32px; }
table { width: 100%; border-collapse: collapse; }
th { background: #0f172a; color: #64748b; font-size: .75rem; text-transform: uppercase;
     letter-spacing: .05em; padding: 10px 16px; text-align: left; }
td { padding: 10px 16px; border-top: 1px solid #1e293b; font-size: .875rem; }
tr:hover td { background: #263548; }
a { color: #38bdf8; text-decoration: none; }
a:hover { text-decoration: underline; }
.badge { background: #0f172a; border: 1px solid #334155; border-radius: 4px;
         padding: 2px 8px; font-size: .75rem; color: #94a3b8; }
.empty { color: #64748b; padding: 24px 16px; font-size: .875rem; }
nav { font-size: .875rem; color: #64748b; margin-bottom: 20px; }
nav a { color: #38bdf8; }
"""


@router.get("/", response_class=HTMLResponse)
async def bucket_list():
    buckets = list_buckets()
    rows = ""
    for b in buckets:
        try:
            objects = list_objects(b["name"])
            count = len(objects)
            total_size = _fmt_size(sum(o["size"] for o in objects))
        except Exception:
            count, total_size = 0, "—"
        safe_name = escape(b["name"])
        rows += (
            f"<tr>"
            f"<td><a href='/browse/{safe_name}/'>{safe_name}</a></td>"
            f"<td>{count} objects</td>"
            f"<td>{total_size}</td>"
            f"<td>{_fmt_date(b['creation_date'])}</td>"
            f"</tr>"
        )
    if not rows:
        rows = "<tr><td colspan='4' class='empty'>No buckets yet. Create one via the API.</td></tr>"

    return HTMLResponse(f"""<!doctype html><html lang='en'><head>
<meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>
<title>Personal S3 — Buckets</title><style>{_CSS}</style></head><body>
<header><span class='logo'>🪣</span><h1>Personal S3</h1></header>
<main>
<h2>Buckets</h2>
<div class='card'>
<table>
<thead><tr><th>Name</th><th>Objects</th><th>Size</th><th>Created</th></tr></thead>
<tbody>{rows}</tbody>
</table>
</div>
</main></body></html>""")


@router.get("/{bucket}/", response_class=HTMLResponse)
async def object_list(bucket: str):
    try:
        objects = list_objects(bucket)
    except FileNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Bucket not found")

    safe_bucket = escape(bucket)
    rows = ""
    for o in objects:
        safe_key = escape(o["key"])
        rows += (
            f"<tr>"
            f"<td><a href='/browse/{safe_bucket}/{safe_key}'>{safe_key}</a></td>"
            f"<td>{_fmt_size(o['size'])}</td>"
            f"<td>{_fmt_date(o['last_modified'])}</td>"
            f"<td><span class='badge'>{escape(o['etag'])}</span></td>"
            f"</tr>"
        )
    if not rows:
        rows = "<tr><td colspan='4' class='empty'>No objects in this bucket.</td></tr>"

    return HTMLResponse(f"""<!doctype html><html lang='en'><head>
<meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>
<title>{safe_bucket} — Personal S3</title><style>{_CSS}</style></head><body>
<header><span class='logo'>🪣</span><h1>Personal S3</h1></header>
<main>
<nav><a href='/browse/'>Buckets</a> / {safe_bucket}</nav>
<h2>{safe_bucket}</h2>
<div class='card'>
<table>
<thead><tr><th>Key</th><th>Size</th><th>Last Modified</th><th>ETag</th></tr></thead>
<tbody>{rows}</tbody>
</table>
</div>
</main></body></html>""")


@router.get("/{bucket}/{key:path}")
async def download_object(bucket: str, key: str):
    try:
        data, content_type = get_object(bucket, key)
    except FileNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Object not found")
    except ValueError:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Invalid key")

    filename = Path(key).name

    def _stream():
        chunk = 65536
        for i in range(0, len(data), chunk):
            yield data[i:i + chunk]

    return StreamingResponse(
        _stream(),
        media_type=content_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
