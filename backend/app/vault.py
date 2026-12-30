"""Optional encryption for stored scan files: set STORAGE_KEY (a Fernet key). Losing the key loses the files."""
import os
from pathlib import Path

def _fernet():
    key = os.getenv("STORAGE_KEY")
    if not key:
        return None
    from cryptography.fernet import Fernet
    return Fernet(key)

def save(path: Path, data: bytes) -> None:
    f = _fernet()
    path.write_bytes(b"ENC1" + f.encrypt(data) if f else data)

def load(path: Path) -> bytes:
    data = path.read_bytes()
    if not data.startswith(b"ENC1"):
        return data
    f = _fernet()
    if not f:
        raise RuntimeError("STORAGE_KEY is needed to read this file")
    return f.decrypt(data[4:])
