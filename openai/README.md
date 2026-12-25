# OpenAI API

Chat with WePocketModel1.0-4B about text, images, and videos from any OpenAI client.
The same server also shows the Web page.

## Quick start

On the device, from the Demo root, after [Install](../README.md#1-install) and [Get the model](../README.md#2-get-the-model):

```bash
sh openai/start.sh \
  --model-file models/targets/pnpu/WePocketModel1.0-4B-Q4_0.pnpu \
  --mmproj-file models/targets/pnpu/mmproj-WePocketModel1.0-4B-Q8_0.pnpu \
  --port 7860
```

Pass `--no-web` for API-only mode. On dual-NPU QCS9075 devices, pass `--device-id 0,1`.

Leave it running. In a second terminal on the device, enter the Demo root, activate the environment, and run the OpenAI Python client example:

```bash
source .venv/bin/activate
pip install -r openai/requirements.txt
python openai/examples/python/05_multi_turn.py
```

### Server options

| Flag | Default | Description |
| --- | --- | --- |
| `--model-file` | `None` | Path to encrypted LM `.pnpu` file |
| `--mmproj-file` | `None` | Path to encrypted ViT mmproj `.pnpu` file |
| `--context-length` | `auto` | Context window size in tokens |
| `--kv-cache-type` | `auto` | KV cache type (`auto`, `q8_0`, `f16`) |
| `--max-image-tokens` | `1024` | Maximum tokens per image |
| `--max-video-tokens` | `1500` | Maximum tokens per video |
| `--max-concurrency` | `1` | Concurrent request slots (`1..4`) |
| `--no-async-init` | off | Disable parallel initialization (defaults to enabled; `--async-init` also accepted) |
| `--load-threads` | `3` | Parallel initialization thread count when `--async-init` is enabled |
| `--prefill-error-threshold` | `0` | Default prefill error threshold (`0..99`, `0` for peak prefill speed) |
| `--device-id` | `0` | NPU device ID (`0` or `0,1` on QCS9075) |
| `--port` | `7860` | Listen port |
| `--no-web` | off | Run API only without Web UI |

## Examples

| Example | What it does |
| --- | --- |
| [python/05_multi_turn.py](examples/python/05_multi_turn.py) | Multi-turn chat via `client.chat.completions.create` |

## Web page

Open the printed `https://<device-ip>:7860/?token=…` address on your computer and accept the certificate warning once.
The page supports text, image, and video prompts, streaming responses, and a `Prefill error threshold (%)` control.
`--max-tokens N` sets the longest reply on the page (`--max-tokens 0` lets a reply run to its end or to the remaining context).

## Call it from another machine

Start the server with an API key of your choice in a file:

```bash
sh openai/start.sh \
  --model-file models/targets/pnpu/WePocketModel1.0-4B-Q4_0.pnpu \
  --mmproj-file models/targets/pnpu/mmproj-WePocketModel1.0-4B-Q8_0.pnpu \
  --api-key-file <key-file>
```

Copy `run/tls/cert.pem` from the device to the other machine, then run any example there:

```bash
export SSL_CERT_FILE=<path-to>/cert.pem
export OPENAI_BASE_URL=https://<device-ip>:7860/v1
export OPENAI_API_KEY=<your-key>
python openai/examples/python/05_multi_turn.py
```

## Limits

- Supports text, image, and video inputs; unsupported parameters are rejected with `unsupported_parameter`.
- Native Decision (JEV) scoring is exposed via the Python SDK (`model.decide()`) and the Decision Studio Web Demo (`demo/decision/run.sh`).
