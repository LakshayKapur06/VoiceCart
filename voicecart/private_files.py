"""Create owner-private directories without confusing Unix modes with Windows ACLs."""

import os

# Only fixed Windows ACL utilities are invoked, with no shell.
import subprocess  # nosec B404
from pathlib import Path


def create_private_directory(path: Path) -> None:
    """Create a fresh directory; never silently repair permissions on owner data."""
    path.mkdir(mode=0o700, parents=True, exist_ok=False)
    if os.name == "nt":
        # Remove inherited grants, then permit only this user and Windows SYSTEM.
        # Unix chmod bits do not describe who can read a Windows directory.
        system = Path(os.environ["SystemRoot"]) / "System32"
        owner = subprocess.check_output([str(system / "whoami.exe")], text=True).strip()  # nosec B603
        subprocess.run(  # nosec B603
            [
                str(system / "icacls.exe"),
                str(path),
                "/inheritance:r",
                "/grant:r",
                f"{owner}:(OI)(CI)F",
                "*S-1-5-18:(OI)(CI)F",
            ],
            check=True,
            capture_output=True,
            text=True,
        )
    else:
        os.chmod(path, 0o700)
