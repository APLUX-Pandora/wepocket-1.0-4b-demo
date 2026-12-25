# C ABI

`sdk/include/wepocket_4b.h` · `sdk/lib/libwepocket_4b.so` · Native C ABI for WePocketModel1.0-4B multimodal VLM and Decision (JEV) inference on PNPU.

## Build and link

From the Demo root, compile against the shipped header and library; the library carries its QNN runtime:

```bash
runtime_dir=$(python -c "import pathlib,pandora_runtime; print(pathlib.Path(pandora_runtime.__file__).parent)")
cc -std=c99 -I sdk/include your_app.c -L sdk/lib -L"$runtime_dir" -Wl,--no-as-needed -l:libpandora_runtime.so.5 -Wl,--as-needed -Wl,-rpath,"$runtime_dir" -lwepocket_4b -Wl,-rpath,'$ORIGIN/sdk/lib' -o your_app
```

## Lifecycle

```text
wepocket_4b_model_open_with_runtime
  -> wepocket_4b_model_query
  -> [optional] wepocket_4b_cache_create -> wepocket_4b_generate / wepocket_4b_cache_query / wepocket_4b_cache_reset -> wepocket_4b_cache_destroy
  -> [optional] wepocket_4b_decide
  -> wepocket_4b_model_close
```

Every JSON string returned in an `out_*` parameter must be freed with `wepocket_4b_free_string()`. Raw RGB frame buffers returned by `wepocket_4b_preprocess_video()` must be freed with `wepocket_4b_free_buffer()`.

## Functions

| Function | Purpose | Returns |
| --- | --- | --- |
| `wepocket_4b_model_open` | Open model with default runtime; `options_json` accepts `model_file`, `mmproj_file`, `decision_slot_file`, `decision_head_file`, `context_length`, `kv_cache_type`, `max_image_tokens`, `max_video_tokens`, `max_concurrency`, `async_init` (default `true`; `false` uses 1-thread serial load), `load_threads` (`>= 1`, default `3`, active when `async_init=true`), and `prefill_error_threshold` (`0..99`, default `0`) | `wepocket_4b_status_t` |
| `wepocket_4b_model_open_with_runtime` | Open model with an explicit `pandora_runtime_t*` handle | `wepocket_4b_status_t` |
| `wepocket_4b_model_close` | Release the model handle | `void` |
| `wepocket_4b_model_query` | Query model capabilities JSON | `wepocket_4b_status_t` |
| `wepocket_4b_inspect_video` | Probe MP4/MOV video container metadata | `wepocket_4b_status_t` |
| `wepocket_4b_preprocess_video` | Sample and decode video frames according to `video_options_json` | `wepocket_4b_status_t` |
| `wepocket_4b_count_tokens` | Count prompt tokens for a request JSON | `wepocket_4b_status_t` |
| `wepocket_4b_cache_create` | Allocate a multi-turn KV cache handle | `wepocket_4b_status_t` |
| `wepocket_4b_cache_query` | Query cache occupancy JSON (`used_tokens`, `remaining_tokens`, `context_length`, `turns`, `turn_tokens`) | `wepocket_4b_status_t` |
| `wepocket_4b_cache_reset` | Clear KV cache state | `wepocket_4b_status_t` |
| `wepocket_4b_cache_destroy` | Free a KV cache handle | `void` |
| `wepocket_4b_generate` | Run text/image/video generation; `request_json` accepts `messages`, `max_new_tokens` (`null` = unlimited), sampling fields, `video_options`, and `prefill_error_threshold` (`0..99`, default `0`) | `wepocket_4b_status_t` |
| `wepocket_4b_decide` | Run native Decision (JEV) scoring; `request_json` accepts `decision_type` (`"choice"`, `"noul"`, `"score"`, `"rank"`), `candidates`, `context`, `instructions`, `images`, `raw_prompt`, and `prefill_error_threshold` | `wepocket_4b_status_t` |
| `wepocket_4b_last_error` | Return thread-local error message string | `const char*` |
| `wepocket_4b_free_string` | Free a JSON string allocated by the SDK | `void` |
| `wepocket_4b_free_buffer` | Free a raw byte buffer allocated by the SDK | `void` |

## Error codes

| Code | Meaning | What the caller should do |
| --- | --- | --- |
| `WEPOCKET_4B_OK` (`0`) | Success | Continue normally |
| `WEPOCKET_4B_ERR_INPUT` (`1`) | Invalid argument or JSON payload | Fix request fields and retry |
| `WEPOCKET_4B_ERR_UNSUPPORTED` (`2`) | Unsupported option or device setting | Use supported parameters |
| `WEPOCKET_4B_ERR_BUSY` (`3`) | All concurrent slots are busy | Retry after an active request completes |
| `WEPOCKET_4B_ERR_CLOSED` (`4`) | Model or cache handle already closed | Open a new handle |
| `WEPOCKET_4B_ERR_RESOURCE` (`5`) | Context or memory limit exceeded | Shorten input or reset cache |
| `WEPOCKET_4B_ERR_AUTH` (`6`) | Aidlux LMS authorization failed | Check `sudo lms check` and `.pnpu` integrity |
| `WEPOCKET_4B_ERR_BACKEND` (`7`) | PNPU backend error | Check `wepocket_4b_last_error()` |
| `WEPOCKET_4B_ERR_INTERNAL` (`8`) | Unexpected internal error | Inspect `wepocket_4b_last_error()` |

## Threads and ownership

- Up to `max_concurrency` calls to `wepocket_4b_generate()` may run concurrently on the same `wepocket_4b_model_t*` when using distinct `wepocket_4b_cache_t*` handles.
- A single `wepocket_4b_cache_t*` must not be used concurrently from multiple threads.
- `wepocket_4b_last_error()` returns a thread-local null-terminated string valid until the next SDK call on the same thread; do not free it.
- Returning a non-zero value from `wepocket_4b_token_cb` cancels generation cleanly.

## Example

See [sdk/include/wepocket_4b.h](../sdk/include/wepocket_4b.h) and the runnable Python wrappers in [examples/README.md](../examples/README.md).
