"""High-level Python SDK for WePocketModel1.0-4B (VLM + Video + Decision on PNPU)."""
from __future__ import annotations

import ctypes
import json
import os
import queue
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Sequence

import numpy as np

from ._cache import DynamicCache
from ._errors import ClosedError, InputError, UnsupportedFeatureError
from ._native import TOKEN_CB, check, consume_json_ptr, get_lib
from ._runtime import Runtime


@dataclass
class GenerationResult:
    text: str
    finish_reason: str
    usage: dict[str, Any] = field(default_factory=dict)
    statistics: dict[str, Any] = field(default_factory=dict)
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    thinking: str = ""


@dataclass
class GenerationUpdate:
    delta: str = ""
    is_final: bool = False
    finish_reason: str | None = None
    result: GenerationResult | None = None
    tool_call_deltas: list[dict[str, Any]] = field(default_factory=list)
    thinking_delta: str = ""


@dataclass
class VideoPreprocessResult:
    width: int
    height: int
    frame_count: int
    timestamps_s: list[float]
    estimated_video_tokens: int
    preprocess_ms: float
    frames: np.ndarray | None = None


@dataclass
class DecisionCandidate:
    index: int
    id: str
    description: str
    logit: float
    probability: float


@dataclass
class DecisionResult:
    decision_type: str
    pred: int
    id: str
    description: str
    confidence: float
    logits: list[float]
    probabilities: list[float]
    candidates: list[DecisionCandidate]
    usage: dict[str, Any] = field(default_factory=dict)
    timings_ms: dict[str, float] = field(default_factory=dict)


def _validate_prefill_error_threshold(val: Any) -> int:
    if isinstance(val, bool) or not isinstance(val, int) or val < 0 or val > 99:
        raise InputError(f"prefill_error_threshold must be an int in [0, 99] (got {val!r})")
    return val


def _normalize_messages(messages: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for m in messages:
        if not isinstance(m, dict) or "role" not in m:
            raise InputError("Each message must be a dict with 'role'")
        c = m.get("content", "")
        if c is None:
            norm_c: Any = ""
        elif isinstance(c, list):
            parts = []
            for p in c:
                if not isinstance(p, dict):
                    continue
                p2 = dict(p)
                if p2.get("type") == "image" and isinstance(p2.get("image"), Path):
                    p2["image"] = str(p2["image"])
                if p2.get("type") == "video" and isinstance(p2.get("video"), Path):
                    p2["video"] = str(p2["video"])
                parts.append(p2)
            norm_c = parts
        else:
            norm_c = str(c)
        item: dict[str, Any] = {"role": m["role"], "content": norm_c}
        if "tool_calls" in m and m["tool_calls"] is not None:
            item["tool_calls"] = list(m["tool_calls"])
        if "tool_call_id" in m and m["tool_call_id"] is not None:
            item["tool_call_id"] = str(m["tool_call_id"])
        if "name" in m and m["name"] is not None:
            item["name"] = str(m["name"])
        out.append(item)
    return out


class _GenerationStream:
    """Iterator returned by generate_stream() exposing .result and .close() for pandora-openai."""

    def __init__(
        self,
        lib: ctypes.CDLL,
        handle: ctypes.c_void_p,
        cache_ptr: ctypes.c_void_p,
        req: dict[str, Any],
        worker_cpus: list[int] | None = None,
    ) -> None:
        self._lib = lib
        self._q: queue.Queue[tuple[str, Any]] = queue.Queue()
        self._cancel = threading.Event()
        self._done = False
        self.result: GenerationResult | None = None

        @TOKEN_CB
        def _cb(buf: bytes, nbytes: int, is_final: int, _ud: ctypes.c_void_p) -> int:
            if self._cancel.is_set():
                return 1
            if nbytes > 0 and buf:
                text = ctypes.string_at(buf, nbytes).decode("utf-8", errors="replace")
                self._q.put(("delta", text))
            return 0

        self._cb_ref = _cb

        def _worker() -> None:
            if worker_cpus and hasattr(os, "sched_setaffinity"):
                try:
                    os.sched_setaffinity(0, set(worker_cpus))
                except OSError:
                    pass
            try:
                out = ctypes.c_void_p()
                check(
                    self._lib,
                    self._lib.wepocket_4b_generate(
                        handle, cache_ptr, json.dumps(req).encode("utf-8"),
                        self._cb_ref, None, ctypes.byref(out)
                    ),
                )
                data = json.loads(consume_json_ptr(self._lib, out))
                res = GenerationResult(
                    text=data.get("text", ""),
                    finish_reason=data.get("finish_reason", "stop"),
                    usage=data.get("usage", {}),
                    statistics=data.get("statistics", {}),
                    tool_calls=data.get("tool_calls", []),
                )
                self._q.put(("done", res))
            except BaseException as exc:
                self._q.put(("err", exc))

        self._thread = threading.Thread(target=_worker, daemon=True)
        self._thread.start()

    def __iter__(self) -> "_GenerationStream":
        return self

    def __next__(self) -> GenerationUpdate:
        if self._done:
            raise StopIteration
        kind, payload = self._q.get()
        if kind == "delta":
            return GenerationUpdate(delta=payload, is_final=False)
        self._done = True
        self._thread.join(timeout=5.0)
        if kind == "done":
            self.result = payload
            tc_deltas = [
                {
                    "index": idx,
                    "id": tc.get("id", f"call_{idx}"),
                    "name": tc.get("name", ""),
                    "arguments": tc.get("arguments", "{}"),
                }
                for idx, tc in enumerate(payload.tool_calls)
            ]
            return GenerationUpdate(
                delta="",
                is_final=True,
                finish_reason=payload.finish_reason,
                result=payload,
                tool_call_deltas=tc_deltas,
            )
        raise payload

    def __enter__(self) -> "_GenerationStream":
        return self

    def __exit__(self, *args: object) -> None:
        self.close()

    def close(self) -> None:
        self._cancel.set()
        self._done = True
        if self._thread.is_alive():
            self._thread.join(timeout=5.0)


class LanguageModel:
    """WePocketModel1.0-4B multimodal VLM (text, image, video) & Decision model on Qualcomm PNPU."""

    def __init__(self, handle: ctypes.c_void_p, worker_cpus: list[int] | None = None) -> None:
        self._lib = get_lib()
        self._handle: ctypes.c_void_p | None = handle
        self._worker_cpus: list[int] | None = list(worker_cpus) if worker_cpus else None
        self._caps = self._query()

    @classmethod
    def from_pretrained(
        cls,
        model_dir: str | Path | None = None,
        *,
        backend: str = "pnpu",
        model_file: str | Path | None = None,
        mmproj_file: str | Path | None = None,
        decision_slot_file: str | Path | None = None,
        decision_head_file: str | Path | None = None,
        context_length: int | str = "auto",
        kv_cache_type: str = "auto",
        max_image_tokens: int = 1024,
        max_video_tokens: int = 1500,
        max_concurrency: int = 1,
        async_init: bool = True,
        load_threads: int = 3,
        prefill_error_threshold: int = 0,
        runtime: Runtime | None = None,
    ) -> "LanguageModel":
        if backend != "pnpu":
            raise UnsupportedFeatureError(f"WePocketModel1.0-4B supports backend='pnpu' only (got {backend!r})")
        if not isinstance(async_init, bool):
            raise InputError(f"async_init must be a bool (got {async_init!r})")
        if isinstance(load_threads, bool) or not isinstance(load_threads, int) or load_threads < 1:
            raise InputError(f"load_threads must be a positive int >= 1 (got {load_threads!r})")
        if runtime is not None:
            if not isinstance(runtime, Runtime):
                raise InputError("runtime must be a Runtime instance or None")
            if getattr(runtime, "_backend_kind", None) == "qnn":
                raise UnsupportedFeatureError("QnnOptions is not supported by backend='pnpu'; use PnpuOptions")
        lib = get_lib()
        opts: dict[str, Any] = {
            "kv_cache_type": kv_cache_type,
            "max_image_tokens": int(max_image_tokens),
            "max_video_tokens": int(max_video_tokens),
            "max_concurrency": int(max_concurrency),
            "async_init": async_init,
            "load_threads": load_threads,
            "prefill_error_threshold": _validate_prefill_error_threshold(prefill_error_threshold),
        }
        if context_length != "auto":
            opts["context_length"] = int(context_length)
        if model_file is not None:
            opts["model_file"] = str(model_file)
        if mmproj_file is not None:
            opts["mmproj_file"] = str(mmproj_file)
        if decision_slot_file is not None:
            opts["decision_slot_file"] = str(decision_slot_file)
        if decision_head_file is not None:
            opts["decision_head_file"] = str(decision_head_file)

        mdir_b = str(model_dir).encode("utf-8") if model_dir is not None else b""
        opts_b = json.dumps(opts).encode("utf-8")
        rt_ptr = runtime._native_handle() if runtime is not None else ctypes.c_void_p(0)
        worker_cpus: list[int] | None = None
        try:
            if runtime is not None:
                st = runtime.status()
            else:
                with Runtime() as _default_rt:
                    st = _default_rt.status()
            mask_val = st.get("cpu_mask", 0)
            mask = int(mask_val, 16) if isinstance(mask_val, str) else int(mask_val)
            if mask:
                worker_cpus = [cpu for cpu in range(64) if mask & (1 << cpu)]
        except Exception:
            worker_cpus = None
        handle = ctypes.c_void_p()
        check(lib, lib.wepocket_4b_model_open_with_runtime(mdir_b, opts_b, rt_ptr, ctypes.byref(handle)))
        return cls(handle, worker_cpus=worker_cpus)

    def _handle_or_raise(self) -> ctypes.c_void_p:
        if self._handle is None or not self._handle.value:
            raise ClosedError("LanguageModel is closed")
        return self._handle

    def _query(self) -> dict[str, Any]:
        out = ctypes.c_void_p()
        check(self._lib, self._lib.wepocket_4b_model_query(self._handle_or_raise(), ctypes.byref(out)))
        return json.loads(consume_json_ptr(self._lib, out))

    @property
    def capabilities(self) -> dict[str, Any]:
        return dict(self._caps)

    def new_cache(self) -> DynamicCache:
        return DynamicCache(self)

    def inspect_video(self, video_path: str | Path) -> dict[str, Any]:
        out = ctypes.c_void_p()
        check(
            self._lib,
            self._lib.wepocket_4b_inspect_video(
                self._handle_or_raise(), str(video_path).encode("utf-8"), ctypes.byref(out)
            ),
        )
        return json.loads(consume_json_ptr(self._lib, out))

    def preprocess_video(
        self,
        video_path: str | Path,
        *,
        video_options: dict[str, Any] | None = None,
        include_frames: bool = False,
    ) -> VideoPreprocessResult:
        out_meta = ctypes.c_void_p()
        out_rgb = ctypes.c_void_p()
        out_bytes = ctypes.c_size_t(0)
        vopts_b = json.dumps(video_options or {}).encode("utf-8")
        check(
            self._lib,
            self._lib.wepocket_4b_preprocess_video(
                self._handle_or_raise(),
                str(video_path).encode("utf-8"),
                vopts_b,
                1 if include_frames else 0,
                ctypes.byref(out_meta),
                ctypes.byref(out_rgb) if include_frames else None,
                ctypes.byref(out_bytes) if include_frames else None,
            ),
        )
        meta = json.loads(consume_json_ptr(self._lib, out_meta))
        frames = None
        if include_frames and out_rgb.value and out_bytes.value > 0:
            try:
                raw = ctypes.string_at(out_rgb.value, out_bytes.value)
                frames = np.frombuffer(raw, dtype=np.uint8).reshape(
                    (meta["frame_count"], meta["height"], meta["width"], 3)
                ).copy()
            finally:
                self._lib.wepocket_4b_free_buffer(out_rgb)
        return VideoPreprocessResult(
            width=int(meta["width"]),
            height=int(meta["height"]),
            frame_count=int(meta["frame_count"]),
            timestamps_s=[float(x) for x in meta.get("timestamps_s", [])],
            estimated_video_tokens=int(meta.get("estimated_video_tokens", 0)),
            preprocess_ms=float(meta.get("preprocess_ms", 0.0)),
            frames=frames,
        )

    def count_tokens(
        self,
        messages: Sequence[dict[str, Any]],
        *,
        cache: DynamicCache | None = None,
        past_key_values: DynamicCache | None = None,
        video_options: dict[str, Any] | None = None,
        max_new_tokens: int | None = None,
        response_format: dict[str, Any] | None = None,
        tools: Sequence[dict[str, Any]] | None = None,
        tool_choice: str | dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        eff_cache = past_key_values if past_key_values is not None else cache
        req: dict[str, Any] = {"messages": _normalize_messages(messages)}
        if video_options is not None:
            req["video_options"] = dict(video_options)
        if max_new_tokens is not None:
            req["max_new_tokens"] = int(max_new_tokens)
        if response_format is not None:
            if not isinstance(response_format, dict):
                raise InputError("response_format must be a dict or None")
            req["response_format"] = dict(response_format)
        if tools is not None:
            req["tools"] = list(tools)
        if tool_choice is not None:
            req["tool_choice"] = tool_choice
        if eff_cache is None:
            cache_ptr = ctypes.c_void_p(0)
        else:
            if eff_cache._closed:
                raise ClosedError("DynamicCache is closed")
            if eff_cache._handle is None:
                cache_ptr = ctypes.c_void_p(0)
            else:
                cache_ptr = eff_cache._bind_or_check(self)
        out = ctypes.c_void_p()
        check(
            self._lib,
            self._lib.wepocket_4b_count_tokens(
                self._handle_or_raise(), cache_ptr, json.dumps(req).encode("utf-8"), ctypes.byref(out)
            ),
        )
        return json.loads(consume_json_ptr(self._lib, out))

    def _build_gen_req(
        self,
        messages: Sequence[dict[str, Any]],
        *,
        video_options: dict[str, Any] | None,
        max_new_tokens: int | None,
        do_sample: bool,
        temperature: float,
        top_p: float,
        top_k: int,
        repetition_penalty: float,
        presence_penalty: float,
        frequency_penalty: float | None,
        seed: int,
        prefill_error_threshold: int | None,
        response_format: dict[str, Any] | None,
        tools: Sequence[dict[str, Any]] | None,
        tool_choice: str | dict[str, Any] | None,
        parallel_tool_calls: bool | None,
    ) -> dict[str, Any]:
        eff_freq_pen = 0.0 if frequency_penalty is None else float(frequency_penalty)
        eff_parallel_tc = True if parallel_tool_calls is None else bool(parallel_tool_calls)
        req: dict[str, Any] = {
            "messages": _normalize_messages(messages),
            "max_new_tokens": None if max_new_tokens is None else int(max_new_tokens),
            "do_sample": bool(do_sample),
            "temperature": float(temperature),
            "top_p": float(top_p),
            "top_k": int(top_k),
            "repetition_penalty": float(repetition_penalty),
            "presence_penalty": float(presence_penalty),
            "frequency_penalty": eff_freq_pen,
            "seed": int(seed),
            "parallel_tool_calls": eff_parallel_tc,
        }
        if video_options is not None:
            req["video_options"] = dict(video_options)
        if prefill_error_threshold is not None:
            req["prefill_error_threshold"] = _validate_prefill_error_threshold(prefill_error_threshold)
        if response_format is not None:
            if not isinstance(response_format, dict):
                raise InputError("response_format must be a dict or None")
            req["response_format"] = dict(response_format)
        if tools is not None:
            req["tools"] = list(tools)
        if tool_choice is not None:
            req["tool_choice"] = tool_choice
        return req

    def generate(
        self,
        messages: Sequence[dict[str, Any]],
        *,
        cache: DynamicCache | None = None,
        past_key_values: DynamicCache | None = None,
        video_options: dict[str, Any] | None = None,
        max_new_tokens: int | None = None,
        do_sample: bool = False,
        temperature: float = 1.0,
        top_p: float = 1.0,
        top_k: int = 0,
        repetition_penalty: float = 1.0,
        presence_penalty: float = 0.0,
        frequency_penalty: float | None = 0.0,
        seed: int = 42,
        prefill_error_threshold: int | None = None,
        response_format: dict[str, Any] | None = None,
        tools: Sequence[dict[str, Any]] | None = None,
        tool_choice: str | dict[str, Any] | None = None,
        parallel_tool_calls: bool | None = True,
    ) -> GenerationResult:
        req = self._build_gen_req(
            messages, video_options=video_options, max_new_tokens=max_new_tokens,
            do_sample=do_sample, temperature=temperature, top_p=top_p, top_k=top_k,
            repetition_penalty=repetition_penalty, presence_penalty=presence_penalty,
            frequency_penalty=frequency_penalty, seed=seed,
            prefill_error_threshold=prefill_error_threshold,
            response_format=response_format, tools=tools,
            tool_choice=tool_choice, parallel_tool_calls=parallel_tool_calls,
        )
        eff_cache = past_key_values if past_key_values is not None else cache
        cache_ptr = eff_cache._bind_or_check(self) if eff_cache is not None else ctypes.c_void_p(0)
        out = ctypes.c_void_p()
        check(
            self._lib,
            self._lib.wepocket_4b_generate(
                self._handle_or_raise(), cache_ptr, json.dumps(req).encode("utf-8"),
                TOKEN_CB(0), None, ctypes.byref(out)
            ),
        )
        data = json.loads(consume_json_ptr(self._lib, out))
        return GenerationResult(
            text=data.get("text", ""),
            finish_reason=data.get("finish_reason", "stop"),
            usage=data.get("usage", {}),
            statistics=data.get("statistics", {}),
            tool_calls=data.get("tool_calls", []),
        )

    def generate_stream(
        self,
        messages: Sequence[dict[str, Any]],
        *,
        cache: DynamicCache | None = None,
        past_key_values: DynamicCache | None = None,
        video_options: dict[str, Any] | None = None,
        max_new_tokens: int | None = None,
        do_sample: bool = False,
        temperature: float = 1.0,
        top_p: float = 1.0,
        top_k: int = 0,
        repetition_penalty: float = 1.0,
        presence_penalty: float = 0.0,
        frequency_penalty: float | None = 0.0,
        seed: int = 42,
        prefill_error_threshold: int | None = None,
        response_format: dict[str, Any] | None = None,
        tools: Sequence[dict[str, Any]] | None = None,
        tool_choice: str | dict[str, Any] | None = None,
        parallel_tool_calls: bool | None = True,
    ) -> _GenerationStream:
        req = self._build_gen_req(
            messages, video_options=video_options, max_new_tokens=max_new_tokens,
            do_sample=do_sample, temperature=temperature, top_p=top_p, top_k=top_k,
            repetition_penalty=repetition_penalty, presence_penalty=presence_penalty,
            frequency_penalty=frequency_penalty, seed=seed,
            prefill_error_threshold=prefill_error_threshold,
            response_format=response_format, tools=tools,
            tool_choice=tool_choice, parallel_tool_calls=parallel_tool_calls,
        )
        eff_cache = past_key_values if past_key_values is not None else cache
        cache_ptr = eff_cache._bind_or_check(self) if eff_cache is not None else ctypes.c_void_p(0)
        return _GenerationStream(self._lib, self._handle_or_raise(), cache_ptr, req, worker_cpus=self._worker_cpus)

    def decide(
        self,
        candidates: Sequence[str | dict[str, Any]] | None = None,
        *,
        decision_type: str = "choice",
        context: str = "",
        instructions: str = "",
        image: str | Path | None = None,
        images: Sequence[str | Path] | None = None,
        raw_prompt: str | None = None,
        prefill_error_threshold: int | None = None,
    ) -> DecisionResult:
        """Run native WePocketModel1.0 Decision (JEV) inference on the loaded model."""
        req: dict[str, Any] = {
            "decision_type": decision_type,
            "context": context,
            "instructions": instructions,
        }
        if candidates is not None:
            req["candidates"] = list(candidates)
        img_list: list[str] = []
        if image is not None:
            img_list.append(str(image))
        if images is not None:
            img_list.extend(str(x) for x in images)
        if img_list:
            req["images"] = img_list
        if raw_prompt is not None:
            req["raw_prompt"] = raw_prompt
        if prefill_error_threshold is not None:
            req["prefill_error_threshold"] = _validate_prefill_error_threshold(prefill_error_threshold)

        out = ctypes.c_void_p()
        check(
            self._lib,
            self._lib.wepocket_4b_decide(
                self._handle_or_raise(), json.dumps(req).encode("utf-8"), ctypes.byref(out)
            ),
        )
        data = json.loads(consume_json_ptr(self._lib, out))
        cands = [
            DecisionCandidate(
                index=int(c["index"]),
                id=str(c["id"]),
                description=str(c["description"]),
                logit=float(c["logit"]),
                probability=float(c["probability"]),
            )
            for c in data.get("candidates", [])
        ]
        return DecisionResult(
            decision_type=data["decision_type"],
            pred=int(data["pred"]),
            id=str(data["id"]),
            description=str(data["description"]),
            confidence=float(data["confidence"]),
            logits=[float(x) for x in data.get("logits", [])],
            probabilities=[float(x) for x in data.get("probabilities", [])],
            candidates=cands,
            usage=data.get("usage", {}),
            timings_ms=data.get("timings_ms", {}),
        )

    def close(self) -> None:
        if self._handle is not None and self._handle.value:
            self._lib.wepocket_4b_model_close(self._handle)
            self._handle = None

    def __enter__(self) -> "LanguageModel":
        return self

    def __exit__(self, *args: object) -> None:
        self.close()

    def __del__(self) -> None:
        try:
            self.close()
        except Exception:
            pass
