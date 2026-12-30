"""Embedded VeinDB with a bundled native library."""
from pathlib import Path

from .vein import Error, Optimistic, Session, Store, Watch

__all__ = ["open", "Error", "Session", "Watch", "Optimistic"]


def open(path, create=False):
    """Open one writer. With create=True, require a fresh directory."""
    store = Store(Path(__file__).with_name("libvein.so"), path)
    if create:
        store.create()
    return store.connect()
