import json
import os
from pathlib import Path

STORAGE_ROOT = Path(os.getenv("STORAGE_ROOT", "storage"))
CREDENTIALS_FILE = Path(os.getenv("CREDENTIALS_FILE", "credentials.json"))
REGION = os.getenv("AWS_REGION", "us-east-1")
SERVICE = "s3"

def load_credentials() -> dict[str, str]:
    """Returns {access_key: secret_key} mapping.
    Priority: CREDENTIALS_JSON env var > CREDENTIALS_FILE > hardcoded default.
    """
    raw = os.getenv("CREDENTIALS_JSON")
    if raw:
        return json.loads(raw)
    if CREDENTIALS_FILE.exists():
        return json.loads(CREDENTIALS_FILE.read_text())
    # Dev-only default — never use in production
    return {"AKIAIOSFODNN7EXAMPLE": "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY"}
