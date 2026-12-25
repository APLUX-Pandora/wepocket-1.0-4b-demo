"""Multi-turn DynamicCache for WePocketModel1.0-4B."""
from __future__ import annotations

import ctypes
import json
import shutil
import time
from pathlib import Path
from typing import TYPE_CHECKING, Any

from ._errors import ClosedError, InputError, ResourceError
from ._native import check, consume_json_ptr, get_lib

if TYPE_CHECKING:
    from ._model import LanguageModel


class DynamicCache:
    """Cross-turn KV cache; may be constructed unbound (DynamicCache()) or bound (DynamicCache(model))."""

    def __init__(self, model: "LanguageModel | None" = None) -> None:
        self._lib = get_lib()
        self._model: "LanguageModel | None" = None
        self._handle: ctypes.c_void_p | None = None
        self._closed = False
        if model is not None:
            self._bind_or_check(model)

    @classmethod
    def _from_handle(cls, model: "LanguageModel", handle: ctypes.c_void_p) -> "DynamicCache":
        obj = cls.__new__(cls)
        obj._lib = get_lib()
        obj._model = model
        obj._handle = handle
        obj._closed = False
        return obj

    def _bind_or_check(self, model: "LanguageModel") -> ctypes.c_void_p:
        if self._closed:
            raise ClosedError("DynamicCache is closed")
        if self._handle is None:
            ptr = ctypes.c_void_p()
            check(self._lib, self._lib.wepocket_4b_cache_create(model._handle_or_raise(), ctypes.byref(ptr)))
            self._model = model
            self._handle = ptr
            return ptr
        if self._model is not model:
            raise InputError("DynamicCache is bound to a different LanguageModel instance")
        if not self._handle.value:
            raise ClosedError("DynamicCache is closed")
        return self._handle

    def _handle_or_raise(self) -> ctypes.c_void_p:
        if self._closed or self._handle is None or not self._handle.value:
            raise ClosedError("DynamicCache is closed")
        return self._handle

    def query(self) -> dict[str, Any]:
        if self._closed:
            raise ClosedError("DynamicCache is closed")
        if self._handle is None:
            return {
                "used_tokens": 0,
                "logical_history_tokens": 0,
                "remaining_tokens": 0,
                "context_length": 0,
                "context_capacity": 0,
                "context_usable_tokens": 0,
                "turns": 0,
                "system_tokens": 0,
                "turn_tokens": [],
                "valid": True,
            }
        out = ctypes.c_void_p()
        check(self._lib, self._lib.wepocket_4b_cache_query(self._handle_or_raise(), ctypes.byref(out)))
        return json.loads(consume_json_ptr(self._lib, out))

    def reset(self) -> None:
        if self._closed:
            raise ClosedError("DynamicCache is closed")
        if self._handle is None:
            return
        check(self._lib, self._lib.wepocket_4b_cache_reset(self._handle_or_raise()))

    def save(self, path: str | Path) -> dict[str, Any]:
        if self._closed:
            raise ClosedError("DynamicCache is closed")
        if self._handle is None:
            raise InputError("Cannot save an unbound DynamicCache before its first turn")
        p = Path(path)
        created_dir = False
        if not p.exists() and not p.suffix:
            try:
                p.mkdir(mode=0o700, parents=True, exist_ok=True)
            except OSError as exc:
                raise ResourceError(f"Failed to create snapshot directory {p}: {exc}") from exc
            created_dir = True
        t0 = time.perf_counter()
        try:
            check(
                self._lib,
                self._lib.wepocket_4b_cache_save(
                    self._handle_or_raise(), str(p).encode("utf-8")
                ),
            )
        except Exception:
            if created_dir:
                shutil.rmtree(p, ignore_errors=True)
            raise
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        target = p / "snapshot.bin" if p.is_dir() else p
        total_bytes = target.stat().st_size if target.is_file() else 0
        return {
            "path": str(p),
            "save_ms": elapsed_ms,
            "total_bytes": int(total_bytes),
        }

    @classmethod
    def load(cls, path: str | Path, model: "LanguageModel") -> "DynamicCache":
        lib = get_lib()
        ptr = ctypes.c_void_p()
        check(
            lib,
            lib.wepocket_4b_cache_load(
                model._handle_or_raise(), str(path).encode("utf-8"), ctypes.byref(ptr)
            ),
        )
        return cls._from_handle(model, ptr)

    def close(self) -> None:
        self._closed = True
        if self._handle is not None and self._handle.value:
            self._lib.wepocket_4b_cache_destroy(self._handle)
            self._handle = None
        self._model = None

    def __enter__(self) -> "DynamicCache":
        return self

    def __exit__(self, *args: object) -> None:
        self.close()

    def __del__(self) -> None:
        try:
            self.close()
        except Exception:
            pass
