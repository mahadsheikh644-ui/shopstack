"""Create .env with random passwords. Never overwrites an existing one."""

import os
import secrets
import sys
from pathlib import Path

path = Path(__file__).parent.parent / ".env"
names = ("POSTGRES_PASSWORD", "JWT_SECRET", "GRAFANA_PASSWORD")
text = "".join(f"{name}={secrets.token_hex(32)}\n" for name in names)
try:
    # 0o600: on Linux, only the owner can read it.
    with open(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as file:
        file.write(text + "HTTP_PORT=8080\n")
except FileExistsError:
    sys.exit(".env already exists, so nothing was changed")
print("Created .env. Keep it private: it holds your passwords.")
