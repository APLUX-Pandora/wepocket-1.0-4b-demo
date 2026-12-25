"""Pandora WePocketModel1.0-4B error hierarchy."""
from __future__ import annotations


class GenerationError(RuntimeError):
    """Base error for WePocketModel1.0-4B SDK operations."""


class InputError(GenerationError):
    """Invalid input arguments, paths, or message format."""


class UnsupportedFeatureError(GenerationError):
    """Requested feature or hardware option is unsupported."""


class BusyError(GenerationError):
    """Model is busy."""


class ClosedError(GenerationError):
    """Operation attempted on a closed model or cache."""


class ResourceError(GenerationError):
    """Context length, memory, or NPU resource limit exceeded."""


class AuthorizationError(GenerationError):
    """Aidlux LMS authorization rejected."""


class BackendError(GenerationError):
    """PNPU / Hexagon HTP backend failure."""


class InferenceError(GenerationError):
    """Internal inference error."""


_STATUS_MAP = {
    1: InputError,
    2: UnsupportedFeatureError,
    3: BusyError,
    4: ClosedError,
    5: ResourceError,
    6: AuthorizationError,
    7: BackendError,
    8: InferenceError,
}


def raise_for_status(status: int, message: str) -> None:
    if status == 0:
        return
    exc_cls = _STATUS_MAP.get(status, InferenceError)
    raise exc_cls(message or f"wepocket_4b error code {status}")
