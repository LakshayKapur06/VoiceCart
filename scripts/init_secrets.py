"""Explicit private local secrets provisioning; never prints secret values."""

import os
import secrets
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from voicecart.private_files import create_private_directory

root = Path(".secrets")
create_private_directory(root)
for name in ("database_password", "http_secret", "admin_token", "integration_token"):
    descriptor = os.open(root / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w") as target:
        target.write(secrets.token_urlsafe(48) + "\n")
        target.flush()
        if os.name != "nt":
            # The private parent protects host access. Docker mounts each secret
            # read-only, where the nonroot application can read the bound file.
            os.fchmod(target.fileno(), 0o444)
    print("Created private file:", root / name)
