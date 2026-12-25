#!/usr/bin/env python3
"""WePocketModel1.0-4B Decision Studio Web Demo backed directly by pandora_wepocket_4b Python SDK."""
from __future__ import annotations

import argparse
import base64
import binascii
import json
import mimetypes
import os
import signal
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

from pandora_wepocket_4b import GenerationError, LanguageModel, PnpuOptions, Runtime

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
MAX_BODY = 12 * 1024 * 1024
MAX_IMAGE = 8 * 1024 * 1024
PUBLIC_MODEL = "wepocket-1.0-4b"


def _parse_device_ids(val: str) -> int | list[int]:
    parts = [int(x.strip()) for x in val.split(",") if x.strip()]
    return parts[0] if len(parts) == 1 else parts


class State:
    def __init__(self, args: argparse.Namespace) -> None:
        self.presets = json.loads((HERE / "presets.json").read_text())
        for preset in self.presets:
            preset["request"]["model"] = PUBLIC_MODEL
        self.by_id = {p["id"]: p for p in self.presets}
        self.lock = threading.Lock()
        self.busy = False
        self.runtime = Runtime(
            pnpu=PnpuOptions(performance_mode=args.performance_mode, device_id=args.device_id)
        )
        self.model = LanguageModel.from_pretrained(
            args.model_dir,
            backend="pnpu",
            model_file=args.model_file,
            mmproj_file=args.mmproj_file,
            decision_slot_file=args.decision_slot_file,
            decision_head_file=args.decision_head_file,
            context_length=args.context_length,
            prefill_error_threshold=args.prefill_error_threshold,
            runtime=self.runtime,
        )
        self.context_length = int(self.model.capabilities.get("context_capacity") or args.context_length)
        if not self.model.capabilities.get("decision"):
            raise RuntimeError(
                "Decision assets (decision_slot.f32 & decision_head.f32) were not loaded. "
                "Place them alongside the .pnpu files or pass --decision-slot-file / --decision-head-file."
            )

    def close(self) -> None:
        self.model.close()
        self.runtime.close()


class Handler(BaseHTTPRequestHandler):
    server_version = "WePocketDecisionStudio/1"

    def reply(self, status: int, obj: object) -> None:
        data = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def serve_file(self, path: Path) -> None:
        try:
            data = path.read_bytes()
        except OSError:
            self.reply(404, {"error": "File not found"})
            return
        self.send_response(200)
        self.send_header("Content-Type", mimetypes.guess_type(str(path))[0] or "application/octet-stream")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        path = unquote(urlsplit(self.path).path)
        state: State = self.server.state  # type: ignore[attr-defined]
        if path == "/api/info":
            self.reply(200, {
                "ready": True,
                "busy": state.busy,
                "model": PUBLIC_MODEL,
                "context_length": state.context_length,
                "max_image_bytes": MAX_IMAGE,
            })
        elif path == "/api/presets":
            self.reply(200, state.presets)
        elif path == "/":
            self.serve_file(HERE / "static/index.html")
        elif path.startswith(("/static/", "/media/")):
            base = HERE / path.split("/")[1]
            candidate = (HERE / path.lstrip("/")).resolve()
            if candidate.is_relative_to(base.resolve()) and candidate.is_file():
                self.serve_file(candidate)
            else:
                self.reply(404, {"error": "File not found"})
        else:
            self.reply(404, {"error": "Unknown endpoint"})

    def do_POST(self) -> None:
        if urlsplit(self.path).path != "/api/run":
            self.reply(404, {"error": "Unknown endpoint"})
            return
        state: State = self.server.state  # type: ignore[attr-defined]
        tmp_img: Path | None = None
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= MAX_BODY:
                self.reply(413, {"error": "Request must be nonempty and at most 12 MiB"})
                return
            body = json.loads(self.rfile.read(length))
            if not isinstance(body, dict):
                raise ValueError("Request body must be a JSON object")
            req = body.get("request")
            if not isinstance(req, dict) or "state" not in req:
                raise ValueError("A request object with state is required")
            questions = req.get("questions")
            if not isinstance(questions, dict) or not 1 <= len(questions) <= 12:
                raise ValueError("Provide between 1 and 12 questions")

            for qid, q in questions.items():
                if not isinstance(q, dict):
                    raise ValueError(f"Question '{qid}' must be a JSON object")
                qtype = q.get("type", "choice")
                if not isinstance(qtype, str):
                    raise ValueError(f"Question '{qid}' type must be a string")
                instr = q.get("instructions", "")
                if not isinstance(instr, str):
                    raise ValueError(f"Question '{qid}' instructions must be a string")
                if qtype == "noul":
                    pass
                elif qtype == "choice":
                    crit = q.get("criteria")
                    if not isinstance(crit, dict) or len(crit) < 2:
                        raise ValueError(f"Choice question '{qid}' requires criteria as a dict with at least 2 options")
                    for ck, cv in crit.items():
                        if not isinstance(ck, str) or not ck.strip() or not isinstance(cv, str) or not cv.strip():
                            raise ValueError(f"Choice question '{qid}' criteria keys and values must be nonempty strings")
                elif qtype == "score":
                    crit = q.get("criteria")
                    if not isinstance(crit, list) or len(crit) < 2:
                        raise ValueError(f"Score question '{qid}' requires criteria as a list with at least 2 levels")
                    if any(not isinstance(item, str) or not item.strip() for item in crit):
                        raise ValueError(f"Score question '{qid}' criteria items must be nonempty strings")
                else:
                    raise ValueError(f"Unsupported question type: {qtype}")

            preset_id = body.get("preset_id")
            preset = state.by_id.get(preset_id) if isinstance(preset_id, str) else None
            upload = body.get("image_base64")
            img_path: Path | None = None
            if upload is not None:
                if not isinstance(upload, str):
                    raise ValueError("image_base64 must be a base64-encoded string")
                data = base64.b64decode(upload, validate=True)
                if not data or len(data) > MAX_IMAGE:
                    raise ValueError("Image must be nonempty and at most 8 MiB")
                ext = ".jpg" if data.startswith(b"\xff\xd8\xff") else ".png" if data.startswith(b"\x89PNG\r\n\x1a\n") else None
                if ext is None:
                    raise ValueError("Only JPEG and PNG images are supported")
                fd, tpath = tempfile.mkstemp(prefix="wepocket_dec_", suffix=ext)
                tmp_img = Path(tpath)
                with os.fdopen(fd, "wb") as f:
                    f.write(data)
                img_path = tmp_img
            elif preset:
                img_path = HERE / "media" / preset["file"]

            if not state.lock.acquire(blocking=False):
                self.reply(409, {"error": "The device is busy with another request. Try again shortly."})
                return

            try:
                state.busy = True
                started = time.monotonic()
                ctx_text = req["state"] if isinstance(req["state"], str) else json.dumps(req["state"], ensure_ascii=False)
                answers: dict[str, object] = {}
                logits_map: dict[str, object] = {}
                tot_lm = tot_head = tot_all = 0.0
                tot_tokens = 0

                for qid, q in questions.items():
                    qtype = q.get("type", "choice")
                    instr = q.get("instructions", "")
                    if qtype == "noul":
                        res = state.model.decide(
                            decision_type="noul",
                            context=ctx_text,
                            instructions=instr,
                            image=img_path,
                        )
                        p_true = float(res.probabilities[1]) if len(res.probabilities) > 1 else 0.0
                        answers[qid] = {"type": "noul", "noul": p_true}
                        logits_map[qid] = {"options": ["false", "true"], "logits": res.logits}
                    elif qtype == "choice":
                        crit = q.get("criteria", {})
                        keys = list(crit.keys())
                        cands = [{"id": k, "description": str(crit[k])} for k in keys]
                        res = state.model.decide(
                            candidates=cands,
                            decision_type="choice",
                            context=ctx_text,
                            instructions=instr,
                            image=img_path,
                        )
                        answers[qid] = {
                            "type": "choice",
                            "choice": keys[res.pred],
                            "confidence": float(res.confidence),
                        }
                        logits_map[qid] = {"options": keys, "logits": res.logits}
                    elif qtype == "score":
                        crit = list(q.get("criteria", []))
                        cands = [{"id": str(i), "description": str(label)} for i, label in enumerate(crit)]
                        res = state.model.decide(
                            candidates=cands,
                            decision_type="rank",
                            context=ctx_text,
                            instructions=instr,
                            image=img_path,
                        )
                        exp_score = sum(i * p for i, p in enumerate(res.probabilities))
                        answers[qid] = {"type": "score", "score": float(exp_score)}
                        logits_map[qid] = {"options": [str(i) for i in range(len(crit))], "logits": res.logits}
                    else:
                        raise ValueError(f"Unsupported question type: {qtype}")

                    tm = res.timings_ms
                    tot_lm += float(tm.get("lm_ms", 0.0))
                    tot_head += float(tm.get("head_ms", 0.0))
                    tot_all += float(tm.get("total_ms", 0.0))
                    tot_tokens += int(res.usage.get("prompt_tokens", 0))

                response = {
                    "model": PUBLIC_MODEL,
                    "answers": answers,
                    "decision": {
                        "logits": logits_map,
                        "timing": {
                            "total_ms": tot_all,
                            "tokens": tot_tokens,
                            "slices": len(questions),
                            "vit_ms": 0.0,
                            "prefill_ms": tot_lm,
                            "head_ms": tot_head,
                            "image_prep_ms": 0.0,
                            "encode_ms": 0.0,
                        },
                    },
                }
                reference = (
                    preset["reference"]
                    if preset
                    and upload is None
                    and req.get("state") == preset["request"].get("state")
                    and questions == preset["request"].get("questions")
                    else None
                )
                self.reply(200, {
                    "response": response,
                    "reference": reference,
                    "request_ms": (time.monotonic() - started) * 1000.0,
                })
            finally:
                state.busy = False
                state.lock.release()
        except (ValueError, TypeError, binascii.Error) as exc:
            self.reply(400, {"error": str(exc)})
        except GenerationError as exc:
            print(f"SDK error: {exc}", file=sys.stderr, flush=True)
            self.reply(500, {"error": str(exc)})
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as exc:
            print(f"Server error: {exc}", file=sys.stderr, flush=True)
            self.reply(500, {"error": str(exc)})
        finally:
            if tmp_img is not None:
                try:
                    tmp_img.unlink(missing_ok=True)
                except OSError:
                    pass


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-dir", default=str(ROOT / "models"))
    parser.add_argument("--model-file", default=None)
    parser.add_argument("--mmproj-file", default=None)
    parser.add_argument("--decision-slot-file", default=None)
    parser.add_argument("--decision-head-file", default=None)
    parser.add_argument("--context-length", type=int, default=2048)
    parser.add_argument("--prefill-error-threshold", type=int, default=0)
    parser.add_argument("--performance-mode", default="burst")
    parser.add_argument("--device-id", type=_parse_device_ids, default=0, help="0 or 0,1 on IQ9")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()

    print("Loading WePocketModel1.0-4B PNPU SDK for Decision Studio...", flush=True)
    state = State(args)
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    server.state = state  # type: ignore[attr-defined]

    def stop(*_args: object) -> None:
        threading.Thread(target=server.shutdown, daemon=True).start()

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    print(f"WEPOCKET_DECISION_STUDIO_READY http://{args.host}:{args.port}", flush=True)
    try:
        server.serve_forever()
    finally:
        server.server_close()
        with state.lock:
            state.close()


if __name__ == "__main__":
    main()
