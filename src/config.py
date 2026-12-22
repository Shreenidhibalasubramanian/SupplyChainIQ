"""Central paths and environment configuration."""

import os
from pathlib import Path
from urllib.parse import quote

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
DATA = ROOT / "data"
KAGGLE = "https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce"


def database_url() -> str:
    """Resolve the driver DSN without logging secrets."""
    if url := os.getenv("DATABASE_URL"):
        return url
    if not (password := os.getenv("POSTGRES_PASSWORD")):
        raise ValueError("Set DATABASE_URL or run python scripts/configure.py and start db.")
    user = quote(os.getenv("POSTGRES_USER", "supplychain"), safe="")
    db = quote(os.getenv("POSTGRES_DB", "supplychainiq"), safe="")
    host = os.getenv("POSTGRES_HOST", "127.0.0.1")
    port = int(os.getenv("POSTGRES_PORT", "5434"))
    return f"postgresql://{user}:{quote(password, safe='')}@{host}:{port}/{db}"
