"""Fill missing encryption keys in the ignored .env, without displaying or replacing keys.

Run after copying .env.example to .env: python -m scripts.generate_local_keys
Keep a secure backup: deleting/regenerating keys makes existing encrypted data unreadable.
"""

from pathlib import Path
import secrets

from cryptography.fernet import Fernet
from dotenv import dotenv_values


def main() -> None:
    path = Path(__file__).resolve().parents[3] / ".env"
    if not path.exists():
        raise SystemExit("Copy .env.example to .env first")
    values = dotenv_values(path)
    factories = {"DATA_ENCRYPTION_KEY": lambda: Fernet.generate_key().decode(),
                 "DATA_HASH_KEY": lambda: secrets.token_hex(32), "OTP_HASH_KEY": lambda: secrets.token_hex(32)}
    lines = path.read_text(encoding="utf-8").splitlines()
    generated = []
    for key, factory in factories.items():
        if values.get(key):
            continue
        lines = [line for line in lines if not line.strip().startswith(key + "=")]
        lines.append(f"{key}={factory()}")
        generated.append(key)
    if generated:
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("Generated missing keys: " + ", ".join(generated) if generated else "Existing keys preserved")


if __name__ == "__main__":
    main()
