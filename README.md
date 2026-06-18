# Personal S3

Personal S3-compatible file server with AWS SigV4 authentication and a web browser UI.

## Features

- **S3-compatible REST API** — PUT/GET/DELETE objects, list buckets and objects
- **AWS SigV4 auth** — same HMAC signing as real AWS SDK clients
- **Web browser UI** — `http://localhost:8000/browse/` — no auth needed, read-only
- **CLI client** — `python s3cli.py` for uploads, downloads, and listing
- **OpenAPI docs** — `http://localhost:8000/docs`
- **Rate limiting** — 200 req/min per IP

## Quick Start

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Or with Docker:
```bash
docker compose up
```

## Credentials

Edit `credentials.json`:
```json
{
  "YOUR_ACCESS_KEY": "YOUR_SECRET_KEY"
}
```

Default credentials (change before production use):
- Access key: `AKIAIOSFODNN7EXAMPLE`
- Secret key: `wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY`

## CLI Usage

```bash
# Set credentials
export AWS_ACCESS_KEY_ID=AKIAIOSFODNN7EXAMPLE
export AWS_SECRET_ACCESS_KEY=wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY
export S3_ENDPOINT=http://localhost:8000

# Create bucket
python s3cli.py mb s3://my-bucket

# Upload file
python s3cli.py put photo.jpg s3://my-bucket/photos/photo.jpg

# List objects
python s3cli.py ls s3://my-bucket

# Download file
python s3cli.py get s3://my-bucket/photos/photo.jpg ./photo.jpg

# Delete object
python s3cli.py rm s3://my-bucket/photos/photo.jpg
```

## API Endpoints

All S3 API endpoints require `Authorization: AWS4-HMAC-SHA256 ...` header.

| Method | Path | Description |
|--------|------|-------------|
| GET | `/` | List all buckets |
| PUT | `/{bucket}` | Create bucket |
| DELETE | `/{bucket}` | Delete bucket |
| GET | `/{bucket}?prefix=` | List objects |
| PUT | `/{bucket}/{key}` | Upload object |
| GET | `/{bucket}/{key}` | Download object |
| DELETE | `/{bucket}/{key}` | Delete object |

Web UI (no auth):

| Path | Description |
|------|-------------|
| `/browse/` | Bucket browser |
| `/browse/{bucket}/` | Object listing |
| `/browse/{bucket}/{key}` | Download file |
| `/docs` | OpenAPI docs |
| `/health` | Health check |

## Using with AWS SDK

```python
import boto3

s3 = boto3.client(
    "s3",
    endpoint_url="http://localhost:8000",
    aws_access_key_id="AKIAIOSFODNN7EXAMPLE",
    aws_secret_access_key="wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY",
    region_name="us-east-1",
)

s3.create_bucket(Bucket="my-bucket")
s3.put_object(Bucket="my-bucket", Key="hello.txt", Body=b"Hello, World!")
```
