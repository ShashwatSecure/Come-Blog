"""Local persistent object storage for uploaded documents and generated artifacts."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

from app.core.config import settings

_SAFE_CHARS = re.compile(r"[^A-Za-z0-9._-]+")


def sanitize_filename(filename: str) -> str:
    base = Path(filename).name.strip() or "upload.bin"
    cleaned = _SAFE_CHARS.sub("_", base).strip("._")
    return (cleaned or "upload.bin")[:180]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class LocalObjectStorage:
    """Safe path-contained local filesystem blob store."""

    def __init__(self, root: Path | None = None) -> None:
        self._root = root

    @property
    def root(self) -> Path:
        path = self._root or settings.storage_path
        path.mkdir(parents=True, exist_ok=True)
        return path.resolve()

    def _resolve_key(self, key: str) -> Path:
        cleaned = key.lstrip("/").replace("\\", "/")
        target = (self.root / cleaned).resolve()
        if target != self.root and self.root not in target.parents:
            raise ValueError("Invalid storage key outside storage root")
        return target

    def put_bytes(self, key: str, data: bytes) -> str:
        target = self._resolve_key(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return key

    def get_bytes(self, key: str) -> bytes:
        target = self._resolve_key(key)
        return target.read_bytes()

    def exists(self, key: str) -> bool:
        try:
            return self._resolve_key(key).is_file()
        except ValueError:
            return False

    def delete(self, key: str) -> bool:
        try:
            target = self._resolve_key(key)
        except ValueError:
            return False
        if target.is_file():
            target.unlink()
            return True
        return False


storage = LocalObjectStorage()
