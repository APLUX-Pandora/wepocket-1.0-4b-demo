# Python API

`pandora_wepocket_4b` · Multimodal Vision-Language (text, image, and video) and native Decision (JEV) SDK on the Pandora PNPU backend.

## Quick start

```python
from pandora_wepocket_4b import LanguageModel

with LanguageModel.from_pretrained(
    model_file="models/targets/pnpu/WePocketModel1.0-4B-Q4_0.pnpu",
    mmproj_file="models/targets/pnpu/mmproj-WePocketModel1.0-4B-Q8_0.pnpu",
) as model:
    result = model.generate(
        [
            {
                "role": "user",
                "content": [
                    {"type": "image", "image": "samples/images/sample_frame.png"},
                    {"type": "text", "text": "Describe what is happening in this image concisely."},
                ],
            }
        ],
    )
    print(result.text)
```

## API overview

| Name | Signature | Returns | Purpose |
| --- | --- | --- | --- |
| `LanguageModel.from_pretrained` | `(model_dir=None, *, backend="pnpu", model_file=None, mmproj_file=None, decision_slot_file=None, decision_head_file=None, context_length="auto", kv_cache_type="auto", max_image_tokens=1024, max_video_tokens=1500, max_concurrency=1, async_init=True, load_threads=3, prefill_error_threshold=0, runtime=None)` | `LanguageModel` | Load encrypted `.pnpu` model files |
| `LanguageModel.capabilities` | property | `dict[str, Any]` | Query model capabilities, limits, and supported parameters |
| `LanguageModel.generate` | `(messages, *, cache=None, past_key_values=None, video_options=None, max_new_tokens=None, do_sample=False, temperature=1.0, top_p=1.0, top_k=0, repetition_penalty=1.0, presence_penalty=0.0, frequency_penalty=0.0, seed=42, prefill_error_threshold=None, response_format=None, tools=None, tool_choice=None, parallel_tool_calls=True)` | `GenerationResult` | Run multimodal or text generation |
| `LanguageModel.generate_stream` | `(messages, *, cache=None, past_key_values=None, video_options=None, max_new_tokens=None, do_sample=False, temperature=1.0, top_p=1.0, top_k=0, repetition_penalty=1.0, presence_penalty=0.0, frequency_penalty=0.0, seed=42, prefill_error_threshold=None, response_format=None, tools=None, tool_choice=None, parallel_tool_calls=True)` | `Iterator[GenerationUpdate]` | Stream generated UTF-8 deltas |
| `LanguageModel.decide` | `(candidates=None, *, decision_type="choice", context="", instructions="", image=None, images=None, raw_prompt=None, prefill_error_threshold=None)` | `DecisionResult` | Run native Decision (JEV) inference skipping the 248K `lm_head` |
| `LanguageModel.count_tokens` | `(messages, *, cache=None, past_key_values=None, video_options=None, max_new_tokens=None, response_format=None, tools=None, tool_choice=None)` | `dict[str, Any]` | Count prompt and context tokens before generation |
| `LanguageModel.inspect_video` | `(video_path)` | `dict[str, Any]` | Probe container metadata for an MP4/MOV video |
| `LanguageModel.preprocess_video` | `(video_path, *, video_options=None, include_frames=False)` | `VideoPreprocessResult` | Sample and decode video frames according to `video_options` |
| `LanguageModel.new_cache` | `()` | `DynamicCache` | Create a multi-turn KV cache handle |
| `LanguageModel.close` | `()` | `None` | Release the model; safe to call twice |
| `DynamicCache.query` | `()` | `dict[str, Any]` | Return cache occupancy (`used_tokens`, `remaining_tokens`, `context_length`, `turns`, `turn_tokens`) |
| `DynamicCache.reset` | `()` | `None` | Clear KV cache state for a new conversation turn |
| `DynamicCache.save` | `(path)` | `dict[str, Any]` | Save KV cache snapshot and return `{"path", "save_ms", "total_bytes"}` |
| `DynamicCache.load` | `(path, model)` | `DynamicCache` | Restore a `DynamicCache` snapshot for the given `LanguageModel` |
| `DynamicCache.close` | `()` | `None` | Release the cache; safe to call twice |

## Parameters

### `LanguageModel.from_pretrained`

| Parameter | Type | Default | Range / unit | Meaning |
| --- | --- | --- | --- | --- |
| `model_dir` | `str \| Path \| None` | `None` | directory path | Optional model directory containing `models.json` and `targets/pnpu/` |
| `backend` | `str` | `"pnpu"` | `"pnpu"` | Execution backend; any other value raises `UnsupportedFeatureError` |
| `model_file` | `str \| Path \| None` | `None` | `.pnpu` path | Path to encrypted language model `.pnpu` file |
| `mmproj_file` | `str \| Path \| None` | `None` | `.pnpu` path | Path to encrypted vision projector `.pnpu` file |
| `decision_slot_file` | `str \| Path \| None` | `None` | `.f32` path | Optional `decision_slot.f32`; auto-discovered next to `model_file` when omitted |
| `decision_head_file` | `str \| Path \| None` | `None` | `.f32` path | Optional `decision_head.f32`; auto-discovered next to `model_file` when omitted |
| `context_length` | `int \| str` | `"auto"` | `512..train_ctx` or `"auto"` | Context window in tokens |
| `kv_cache_type` | `str` | `"auto"` | `"auto"`, `"q8_0"`, `"f16"` | KV cache precision (`"auto"` resolves to `"q8_0"`) |
| `max_image_tokens` | `int` | `1024` | `64..4096` | Maximum visual tokens allocated per image |
| `max_video_tokens` | `int` | `1500` | `128..4096` | Maximum visual tokens allocated per video |
| `max_concurrency` | `int` | `1` | `1..4` | Concurrent inference slots |
| `async_init` | `bool` | `True` | `True` / `False` | Enable parallel model initialization (`False` falls back to 1-thread serial load) |
| `load_threads` | `int` | `3` | `>= 1` | Parallel initialization thread count when `async_init=True` |
| `prefill_error_threshold` | `int` | `0` | `0..99` (%) | Default prefill error threshold (`0` disables adaptive prefill precision compensation for peak prefill speed; `1..99` sets a per-block relative error tolerance where lower values prioritize higher numerical precision) |
| `runtime` | `Runtime \| None` | `None` | `Runtime` | Optional hardware settings; see [Runtime](RUNTIME_API.md) |

### `generate` and `generate_stream`

| Parameter | Type | Default | Range / unit | Meaning |
| --- | --- | --- | --- | --- |
| `messages` | `Sequence[dict[str, Any]]` | required | chat messages | Role/content messages; multimodal content uses image/video items before text |
| `cache` / `past_key_values` | `DynamicCache \| None` | `None` | `DynamicCache` | Optional multi-turn KV cache (`past_key_values` takes precedence if both are given) |
| `video_options` | `dict[str, Any] \| None` | `None` | sampling options | Optional video frame sampling parameters |
| `max_new_tokens` | `int \| None` | `None` | `>= 1` or `None` | Maximum tokens to generate; `None` generates until EOS or remaining context |
| `do_sample` | `bool` | `False` | `True` / `False` | `False` uses greedy decoding; `True` enables sampling |
| `temperature` | `float` | `1.0` | `> 0.0` | Sampling temperature (used when `do_sample=True`) |
| `top_p` | `float` | `1.0` | `(0.0, 1.0]` | Nucleus sampling cumulative probability |
| `top_k` | `int` | `0` | `>= 0` | Top-k filtering (`0` disables) |
| `repetition_penalty` | `float` | `1.0` | `>= 1.0` | Repetition penalty factor (`1.0` disables) |
| `presence_penalty` | `float` | `0.0` | `[-2.0, 2.0]` | Presence penalty (`0.0` disables) |
| `frequency_penalty` | `float \| None` | `0.0` | `[-2.0, 2.0]` | Frequency penalty (`0.0` or `None` disables) |
| `seed` | `int` | `42` | integer | Random seed for sampling |
| `prefill_error_threshold` | `int \| None` | `None` | `0..99` (%) | Per-request prefill error threshold (`None` uses the model default; `0` disables adaptive precision compensation for peak prefill speed; `1..99` sets a per-block relative error tolerance, e.g. `10`–`20` for higher precision) |
| `response_format` | `dict[str, Any] \| None` | `None` | `text`, `json_object`, `json_schema` | Structured output constraint; `json_schema` enforces a GBNF grammar compiled from the schema |
| `tools` | `Sequence[dict[str, Any]] \| None` | `None` | OpenAI function tool list | Tool definitions exposed to the model for function calling |
| `tool_choice` | `str \| dict[str, Any] \| None` | `None` | `"auto"`, `"none"`, `"required"`, or `{"type": "function", "function": {"name": ...}}` | Controls whether and which tool the model may call |
| `parallel_tool_calls` | `bool \| None` | `True` | `True` / `False` | Allow multiple tool calls in a single response (`None` defaults to `True`) |

### `decide`

| Parameter | Type | Default | Range / unit | Meaning |
| --- | --- | --- | --- | --- |
| `candidates` | `Sequence[str \| dict[str, Any]] \| None` | `None` | `1..256` items | Candidate descriptions or `{id, description}` dicts |
| `decision_type` | `str` | `"choice"` | `"choice"`, `"noul"`, `"score"`, `"rank"` | Decision scoring mode |
| `context` | `str` | `""` | text | Background context for the decision |
| `instructions` | `str` | `""` | text | Task instructions |
| `image` / `images` | `str \| Path \| Sequence` | `None` | image path(s) | Optional single image or list of images |
| `raw_prompt` | `str \| None` | `None` | text | Optional pre-formatted prompt overriding template rendering |
| `prefill_error_threshold` | `int \| None` | `None` | `0..99` (%) | Per-request prefill error threshold (`None` uses the model default; `0` disables adaptive precision compensation for peak prefill speed; `1..99` sets a per-block relative error tolerance) |

## Results and cleanup

### `GenerationResult`

| Field | Type | Meaning |
| --- | --- | --- |
| `text` | `str` | Complete generated text |
| `finish_reason` | `str` | `"stop"`, `"length"`, or `"cancelled"` |
| `usage` | `dict[str, Any]` | Token counts (`prompt_tokens`, `completion_tokens`, `total_tokens`) |
| `statistics` | `dict[str, Any]` | Timing and token metrics (`prompt_tokens`, `generated_tokens`, `video_preprocess_ms`, `prefill_ms`, `ttft_ms`, `decode_ms`, `decode_tps`, `total_ms`, `prefill_error_threshold`) |
| `tool_calls` | `list[dict[str, Any]]` | Parsed tool calls (`id`, `name`, `arguments`) when `tools` is active |
| `thinking` | `str` | Optional reasoning text when emitted |

### `GenerationUpdate`

| Field | Type | Meaning |
| --- | --- | --- |
| `delta` | `str` | Incremental UTF-8 text chunk |
| `is_final` | `bool` | `True` on the final update |
| `finish_reason` | `str \| None` | Populated on the final update |
| `result` | `GenerationResult \| None` | Full `GenerationResult` on the final update |
| `tool_call_deltas` | `list[dict[str, Any]]` | Structured tool call deltas emitted on the final update |
| `thinking_delta` | `str` | Incremental reasoning chunk when emitted |

### `DecisionResult`

| Field | Type | Meaning |
| --- | --- | --- |
| `decision_type` | `str` | `"choice"`, `"noul"`, `"score"`, or `"rank"` |
| `pred` | `int` | Predicted candidate index |
| `id` | `str` | Predicted candidate identifier |
| `description` | `str` | Predicted candidate description |
| `confidence` | `float` | Softmax probability of the predicted candidate |
| `logits` | `list[float]` | Raw decision head logits |
| `probabilities` | `list[float]` | Normalized candidate probabilities |
| `candidates` | `list[DecisionCandidate]` | Per-candidate structured scores |
| `usage` | `dict[str, Any]` | Prompt token counts |
| `timings_ms` | `dict[str, float]` | Stage latencies in milliseconds (`vision_ms`, `lm_ms`, `head_ms`, `total_ms`) |

### Errors

| Exception | When |
| --- | --- |
| `InputError` | Invalid messages, file path, or parameter range |
| `UnsupportedFeatureError` | Unsupported backend, parameter, or device configuration |
| `BusyError` | Concurrent request limit exceeded |
| `ClosedError` | Method called after `close()` on a model or cache |
| `ResourceError` | Memory or context budget exceeded |
| `AuthorizationError` | Aidlux LMS check failed or encrypted package rejected |
| `BackendError` | Native PNPU runtime failure |
| `InferenceError` | Unexpected internal execution error |

### Lifecycle

Create a `LanguageModel` with `from_pretrained()` (preferably as a `with` context manager). Close any active streams and `DynamicCache` instances before closing the model. Calling `close()` more than once is safe.

```python
from pandora_wepocket_4b import DynamicCache, LanguageModel

with LanguageModel.from_pretrained(
    model_file="models/targets/pnpu/WePocketModel1.0-4B-Q4_0.pnpu",
    mmproj_file="models/targets/pnpu/mmproj-WePocketModel1.0-4B-Q8_0.pnpu",
) as model:
    with model.new_cache() as cache:
        r1 = model.generate([{"role": "user", "content": "Hello"}], cache=cache)
        print(cache.query())  # includes used_tokens, remaining_tokens, context_length, turns, turn_tokens
        snap = cache.save("session_cache")  # {"path": ..., "save_ms": ..., "total_bytes": ...}
        with DynamicCache.load(snap["path"], model) as restored:
            r2 = model.generate([{"role": "user", "content": "Continue"}], cache=restored)
        cache.reset()
```

## Advanced

For CPU affinity, performance mode, and single/dual-NPU device selection, see [Runtime](RUNTIME_API.md). For multi-turn caching, video understanding, concurrency, and Decision (JEV) examples, see the [examples](../examples/README.md).
