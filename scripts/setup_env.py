"""Create .env from .env.example, filling in a random admin password and session secret."""

import re
import secrets
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def fill_secrets(text: str) -> str:
    """Give empty admin settings a random value and leave existing values alone."""
    for name, length in (("ADMIN_PASSWORD", 15), ("ADMIN_SESSION_SECRET", 32)):
        line = f"{name}={secrets.token_urlsafe(length)}"
        if not re.search(rf"^{name}=", text, re.M):
            text = f"{text.rstrip()}\n{line}\n"
        else:
            text = re.sub(rf"^{name}=[ \t]*$", line, text, flags=re.M)
    return text


def main() -> None:
    env = ROOT / ".env"
    source = env if env.exists() else ROOT / ".env.example"
    env.write_text(fill_secrets(source.read_text(encoding="utf-8")), encoding="utf-8")
    print("Ready. The admin password is the ADMIN_PASSWORD value in .env")


if __name__ == "__main__":
    main()
