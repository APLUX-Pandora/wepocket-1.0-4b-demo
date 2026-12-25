"""ctypes bindings for libwepocket_4b.so."""
from __future__ import annotations

import ctypes
from pathlib import Path
from typing import Optional

from ._errors import raise_for_status

TOKEN_CB = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_char_p, ctypes.c_size_t, ctypes.c_int, ctypes.c_void_p)

_LIB: Optional[ctypes.CDLL] = None


def _preload_pandora_runtime() -> None:
    try:
        import pandora_runtime  # noqa: F401
        rt_dir = Path(pandora_runtime.__file__).resolve().parent
        rt_so = rt_dir / "libpandora_runtime.so.5"
        if rt_so.is_file():
            ctypes.CDLL(str(rt_so), mode=ctypes.RTLD_GLOBAL)
    except Exception:
        pass


def _find_library() -> Path:
    try:
        import _wepocket_4b_native
        p = Path(_wepocket_4b_native.__file__).resolve().parent / "libwepocket_4b.so"
        if p.is_file():
            return p
    except Exception:
        pass
    here = Path(__file__).resolve()
    for base in (here.parent.parent.parent / "lib", here.parent):
        p = base / "libwepocket_4b.so"
        if p.is_file():
            return p
    raise RuntimeError("Could not locate libwepocket_4b.so")


def get_lib() -> ctypes.CDLL:
    global _LIB
    if _LIB is not None:
        return _LIB
    _preload_pandora_runtime()
    lib_path = _find_library()
    lib = ctypes.CDLL(str(lib_path))

    lib.wepocket_4b_last_error.argtypes = []
    lib.wepocket_4b_last_error.restype = ctypes.c_char_p

    lib.wepocket_4b_free_string.argtypes = [ctypes.c_void_p]
    lib.wepocket_4b_free_string.restype = None

    lib.wepocket_4b_free_buffer.argtypes = [ctypes.c_void_p]
    lib.wepocket_4b_free_buffer.restype = None

    lib.wepocket_4b_model_open.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.POINTER(ctypes.c_void_p)]
    lib.wepocket_4b_model_open.restype = ctypes.c_int

    lib.wepocket_4b_model_open_with_runtime.argtypes = [
        ctypes.c_char_p, ctypes.c_char_p, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)
    ]
    lib.wepocket_4b_model_open_with_runtime.restype = ctypes.c_int

    lib.wepocket_4b_model_close.argtypes = [ctypes.c_void_p]
    lib.wepocket_4b_model_close.restype = None

    lib.wepocket_4b_model_query.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
    lib.wepocket_4b_model_query.restype = ctypes.c_int

    lib.wepocket_4b_inspect_video.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.POINTER(ctypes.c_void_p)]
    lib.wepocket_4b_inspect_video.restype = ctypes.c_int

    lib.wepocket_4b_preprocess_video.argtypes = [
        ctypes.c_void_p, ctypes.c_char_p, ctypes.c_char_p, ctypes.c_int,
        ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(ctypes.c_size_t)
    ]
    lib.wepocket_4b_preprocess_video.restype = ctypes.c_int

    lib.wepocket_4b_count_tokens.argtypes = [
        ctypes.c_void_p, ctypes.c_void_p, ctypes.c_char_p, ctypes.POINTER(ctypes.c_void_p)
    ]
    lib.wepocket_4b_count_tokens.restype = ctypes.c_int

    lib.wepocket_4b_cache_create.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
    lib.wepocket_4b_cache_create.restype = ctypes.c_int

    lib.wepocket_4b_cache_destroy.argtypes = [ctypes.c_void_p]
    lib.wepocket_4b_cache_destroy.restype = None

    lib.wepocket_4b_cache_query.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
    lib.wepocket_4b_cache_query.restype = ctypes.c_int

    lib.wepocket_4b_cache_reset.argtypes = [ctypes.c_void_p]
    lib.wepocket_4b_cache_reset.restype = ctypes.c_int

    lib.wepocket_4b_cache_save.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
    lib.wepocket_4b_cache_save.restype = ctypes.c_int

    lib.wepocket_4b_cache_load.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.POINTER(ctypes.c_void_p)]
    lib.wepocket_4b_cache_load.restype = ctypes.c_int

    lib.wepocket_4b_generate.argtypes = [
        ctypes.c_void_p, ctypes.c_void_p, ctypes.c_char_p,
        TOKEN_CB, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)
    ]
    lib.wepocket_4b_generate.restype = ctypes.c_int

    lib.wepocket_4b_decide.argtypes = [
        ctypes.c_void_p, ctypes.c_char_p, ctypes.POINTER(ctypes.c_void_p)
    ]
    lib.wepocket_4b_decide.restype = ctypes.c_int

    _LIB = lib
    return lib


def check(lib: ctypes.CDLL, status: int) -> None:
    if status != 0:
        err = lib.wepocket_4b_last_error()
        msg = err.decode("utf-8", errors="replace") if err else ""
        raise_for_status(status, msg)


def consume_json_ptr(lib: ctypes.CDLL, ptr: ctypes.c_void_p) -> str:
    if not ptr.value:
        return "{}"
    try:
        return ctypes.string_at(ptr.value).decode("utf-8", errors="replace")
    finally:
        lib.wepocket_4b_free_string(ptr)
