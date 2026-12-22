"""Create local .env once. This never prints or overwrites the password."""

import os
import secrets
from pathlib import Path

root = Path(__file__).resolve().parents[1]


def configure(directory: Path) -> None:
    """Set a random local password and let the ETL write files as the user."""
    template = (directory / ".env.example").read_text(encoding="utf-8")
    config = template.replace(
        "POSTGRES_PASSWORD=\n", f"POSTGRES_PASSWORD={secrets.token_hex(24)}\n"
    )
    if hasattr(os, "getuid") and os.getuid() != 0:
        config = config.replace("LOCAL_UID=1000", f"LOCAL_UID={os.getuid()}")
        config = config.replace("LOCAL_GID=1000", f"LOCAL_GID={os.getgid()}")
    path = directory / ".env"
    try:
        # O_EXCL prevents a second run from changing an existing database password.
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        print("Existing .env left unchanged.")
        return
    with os.fdopen(fd, "w", encoding="utf-8") as file:
        file.write(config)
    print("Created private .env with a new local database password.")


if __name__ == "__main__":
    configure(root)
