#!/usr/bin/env python3
"""OpenAI-compatible HTTP server and Web UI for WePocketModel1.0-4B."""
from __future__ import annotations

import argparse
import signal
from pathlib import Path

from pandora_openai import WebConfig, serve
from pandora_wepocket_4b import LanguageModel, PnpuOptions, Runtime


def _parse_context_length(val: str) -> int | str:
    if val == "auto":
        return "auto"
    n = int(val)
    if n < 512:
        raise argparse.ArgumentTypeError("context-length must be >= 512")
    return n


def _parse_device_ids(val: str) -> int | list[int]:
    parts = [int(x.strip()) for x in val.split(",") if x.strip()]
    if not parts:
        raise argparse.ArgumentTypeError("device-id must be an integer or comma-separated list (e.g. 0 or 0,1)")
    return parts[0] if len(parts) == 1 else parts


def _on_sigterm(_signum: int, _frame: object) -> None:
    raise KeyboardInterrupt


def main() -> None:
    signal.signal(signal.SIGTERM, _on_sigterm)
    parser = argparse.ArgumentParser(description="Pandora WePocketModel1.0-4B OpenAI server (PNPU)")
    parser.add_argument("--backend", choices=["pnpu"], default="pnpu", help="Inference backend (default: pnpu)")
    parser.add_argument("--model-dir", default="models", help="Model directory (default: models)")
    parser.add_argument("--model-file", default=None, help="Path to encrypted LM .pnpu file")
    parser.add_argument("--mmproj-file", default=None, help="Path to encrypted ViT mmproj .pnpu file")
    parser.add_argument("--decision-slot-file", default=None, help="Optional path to decision_slot.f32")
    parser.add_argument("--decision-head-file", default=None, help="Optional path to decision_head.f32")
    parser.add_argument("--context-length", type=_parse_context_length, default="auto")
    parser.add_argument("--kv-cache-type", choices=["auto", "q8_0", "f16"], default="auto")
    parser.add_argument("--max-image-tokens", type=int, default=1024)
    parser.add_argument("--max-video-tokens", type=int, default=1500)
    parser.add_argument("--max-concurrency", type=int, default=1, help="Concurrent slots (1..4, default: 1)")
    parser.add_argument("--async-init", dest="async_init", action="store_true", default=True, help="Enable parallel model initialization (default: enabled)")
    parser.add_argument("--no-async-init", dest="async_init", action="store_false", help="Disable parallel model initialization (serial 1-thread load)")
    parser.add_argument("--load-threads", type=int, default=3, help="Parallel initialization thread count when async-init is enabled (default: 3)")
    parser.add_argument("--prefill-error-threshold", type=int, default=0, help="Default prefill error threshold 0..99 (default: 0)")
    parser.add_argument("--performance-mode", default="burst")
    parser.add_argument("--device-id", type=_parse_device_ids, default=0, help="NPU device ID(s), e.g. 0 or 0,1 on IQ9")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=7860)
    parser.add_argument("--max-tokens", type=int, default=0, help="Web UI max output tokens (0 = unlimited)")
    parser.add_argument("--no-web", action="store_true", help="Disable Web UI (API only)")
    parser.add_argument("--api-key-file", default=None)
    parser.add_argument("--storage-dir", default="run")
    args = parser.parse_args()
    if args.backend == "pnpu" and not args.model_file:
        parser.error("--model-file is required for PNPU backend")
    if args.load_threads < 1:
        parser.error("--load-threads must be >= 1")

    runtime = Runtime(pnpu=PnpuOptions(performance_mode=args.performance_mode, device_id=args.device_id))
    root = Path(__file__).resolve().parent.parent

    try:
        with LanguageModel.from_pretrained(
            args.model_dir,
            backend=args.backend,
            model_file=args.model_file,
            mmproj_file=args.mmproj_file,
            decision_slot_file=args.decision_slot_file,
            decision_head_file=args.decision_head_file,
            context_length=args.context_length,
            kv_cache_type=args.kv_cache_type,
            max_image_tokens=args.max_image_tokens,
            max_video_tokens=args.max_video_tokens,
            max_concurrency=args.max_concurrency,
            async_init=args.async_init,
            load_threads=args.load_threads,
            prefill_error_threshold=args.prefill_error_threshold,
            runtime=runtime,
        ) as model:
            inputs = set(model.capabilities.get("inputs", ()))
            examples = [
                {
                    "title": "Text Q&A",
                    "text": "What is the capital of France? Answer in one short sentence.",
                },
            ]
            if "image" in inputs:
                examples.append({
                    "title": "Image understanding",
                    "text": "Describe what is happening in this image concisely.",
                    "media": [str(root / "samples/images/sample_frame.png")],
                })
            if "video" in inputs:
                examples.append({
                    "title": "Video understanding",
                    "text": "Describe the main activity in this video concisely.",
                    "media": [str(root / "samples/videos/home_security_nvr.mp4")],
                })
            web = None if args.no_web else WebConfig(
                title="WePocketModel1.0-4B",
                description="Multimodal text, image, and video VLM running on Qualcomm NPU.",
                examples=examples,
                max_tokens=None if args.max_tokens == 0 else args.max_tokens,
                temperature=0.0,
                top_p=1.0,
                top_k=0,
                repetition_penalty=1.0,
                presence_penalty=0.0,
            )
            serve(
                model,
                model_id="wepocket-1.0-4b",
                host=args.host,
                port=args.port,
                web=web,
                store_dir=Path(args.storage_dir),
                api_key_file=args.api_key_file,
            )
    finally:
        runtime.close()


if __name__ == "__main__":
    main()
