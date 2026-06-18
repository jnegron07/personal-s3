import json
import os
from pathlib import Path

STORAGE_ROOT = Path(os.getenv("STORAGE_ROOT", "storage"))
CREDENTIALS_FILE = Path(os.getenv("CREDENTIALS_FILE", "credentials.json"))
REGION = os.getenv("AWS_REGION", "us-east-1")
SERVICE = "s3"

def load_credentials() -> dict[str, str]:
    """Returns {access_key: secret_key} mapping."""
    if not CREDENTIALS_FILE.exists():
        default = {"AKIAIOSFODNN7EXAMPLE": "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY"}
        CREDENTIALS_FILE.write_text(json.dumps(default, indent=2))
        return default
    return json.loads(CREDENTIALS_FILE.read_text())
