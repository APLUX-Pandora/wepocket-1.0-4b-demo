# WePocketModel1.0-4B

<p align="center">
  <a href="https://huggingface.co/APLUX-Pandora/WePocketModel1.0-4B"><img src="https://img.shields.io/badge/Hugging%20Face-WEPOCKET1.0--4B-E3B800?style=for-the-badge&amp;logo=huggingface&amp;logoColor=FFD21E&amp;labelColor=555555" alt="Hugging Face: WePocketModel1.0-4B"></a>
  <a href="https://github.com/APLUX-Pandora/wepocket-1.0-4b-demo"><img src="https://img.shields.io/badge/GitHub-WEPOCKET1.0--4B-000000?style=for-the-badge&amp;logo=github&amp;logoColor=white&amp;labelColor=555555" alt="GitHub: WePocketModel1.0-4B"></a>
</p>

Multimodal Vision-Language (text, image, and MP4/MOV video) and structured Decision (JEV) inference on Qualcomm Hexagon NPUs via the Pandora PNPU backend.

Based on [WePocketModel1.0-4B](https://huggingface.co/tencent/WePocketModel1.0-4B).

**Demo recording:** reserved for a post-release recording.

## 1. Install

Clone the Demo and enter its root directory:

```bash
git clone https://github.com/APLUX-Pandora/wepocket-1.0-4b-demo.git
cd wepocket-1.0-4b-demo
```

### Prepare the device

Use a compatible Linux device with Aidlux LMS and the required drivers, DSP firmware and BSP/FastRPC support. The SDK includes its QNN runtime libraries; no separate QNN installation or path configuration is required.

Check the activation:

```bash
sudo lms check
```

Continue only when it returns true.

### Install the Demo and SDK

Use Python 3.10–3.12. Create and activate the Demo environment, then install:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

This installs the SDK, the Web Demo and the Hugging Face CLI. To use only the SDK in your own application, see the [SDK installation](sdk/README.md#install).

## 2. Get the model

Download the shared files and one device target. The commands below use QCS8550; for another device, use the folder in the [targets table](docs/MODEL_SETUP.md#targets).

For a private model, run `hf auth login` first.

```bash
hf download APLUX-Pandora/WePocketModel1.0-4B --local-dir models --exclude "targets/*" --exclude "media/*" --exclude README.md --exclude .gitattributes
hf download APLUX-Pandora/WePocketModel1.0-4B --local-dir models --include "targets/pnpu/*"
```

Available encrypted `.pnpu` variants and Decision assets under `targets/pnpu/`:

| Component | Variants | File in `APLUX-Pandora/WePocketModel1.0-4B` |
| --- | --- | --- |
| Language model (`model_file`) | **`Q4_0` (recommended)** | `targets/pnpu/WePocketModel1.0-4B-Q4_0.pnpu` |
| Language model (`model_file`) | `Q4_K_M` | `targets/pnpu/WePocketModel1.0-4B-Q4_K_M.pnpu` |
| Vision projector (`mmproj_file`) | **`Q8_0` (recommended)** | `targets/pnpu/mmproj-WePocketModel1.0-4B-Q8_0.pnpu` |
| Vision projector (`mmproj_file`) | `F16` | `targets/pnpu/mmproj-WePocketModel1.0-4B-F16.pnpu` |
| Decision assets (for `model.decide()`) | `F32` | `targets/pnpu/decision_slot.f32`, `targets/pnpu/decision_head.f32` |

## 3. Run the Web Demo

This repository ships **two separate Web Demos** sharing the same Python SDK (`pandora_wepocket_4b`):

**Generate Web Demo (Chat / VLM, backed by the OpenAI API server)**

```bash
sh openai/start.sh   --model-file models/targets/pnpu/WePocketModel1.0-4B-Q4_0.pnpu   --mmproj-file models/targets/pnpu/mmproj-WePocketModel1.0-4B-Q8_0.pnpu   --port 7860
```

Open the printed `https://<device-ip>:7860/?token=…` address in your browser, accept the certificate warning once, and chat with text, images, or uploaded videos. This launches the OpenAI-compatible API server together with the Chat Web UI. Stop it with `Ctrl+C`.

**Decision Studio Web Demo (Structured Decision, standalone — no OpenAI API server required)**

```bash
bash demo/decision/run.sh --model-dir models --port 8765
```

Open `http://<device-ip>:8765/` in your browser to run `choice`, `noul`, and `score` decisions directly via `model.decide()` without starting the OpenAI server. See the [Decision Studio guide](demo/decision/README.md). On dual-NPU QCS9075 devices, pass `--device-id 0,1` to use both NPUs.

## 4. Python Usage

In the same environment, from the Demo root, a single SDK (`pandora_wepocket_4b.LanguageModel`) provides both **Generate** (`model.generate()`) and **Decision** (`model.decide()`):

**Generate mode (`model.generate()` — multimodal chat)**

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

**Decision mode (`model.decide()` — structured `choice` / `noul` / `score`, no OpenAI server required)**

```python
from pandora_wepocket_4b import LanguageModel

with LanguageModel.from_pretrained(
    model_file="models/targets/pnpu/WePocketModel1.0-4B-Q4_0.pnpu",
    mmproj_file="models/targets/pnpu/mmproj-WePocketModel1.0-4B-Q8_0.pnpu",
) as model:
    choice = model.decide(
        candidates=[
            "An indoor office or room scene",
            "An outdoor highway with cars",
        ],
        decision_type="choice",
        context="Classify the main scene shown in the image.",
        image="samples/images/sample_frame.png",
    )
    print(choice.pred, choice.description, round(choice.confidence, 4))

    noul = model.decide(
        decision_type="noul",
        context="Is there a person visible in the image?",
        image="samples/images/sample_frame.png",
    )
    print(noul.pred, noul.description, round(noul.confidence, 4))
```

Omitting sampling parameters defaults to greedy decoding. Recommended sampling profiles (from `models.json`):

| Mode | `do_sample` | `temperature` | `top_p` | `top_k` | `repetition_penalty` |
| --- | --- | --- | --- | --- | --- |
| Vision-Language (VL) / Text-only | `False` | `1.0` | `1.0` | `0` | `1.0` |

More in the [Python API](sdk/PYTHON_API.md) and [examples](examples/README.md).

## 5. OpenAI API

Call WePocketModel1.0-4B (**Generate** mode) from any OpenAI client; structured **Decision** mode runs directly via the Python SDK (`model.decide()`) or the standalone Decision Studio Web Demo in section 3 without an OpenAI API server. Start the server on the device (the Generate Web Demo in section 3 is the same server; if it is already running, skip this step):

```bash
sh openai/start.sh   --model-file models/targets/pnpu/WePocketModel1.0-4B-Q4_0.pnpu   --mmproj-file models/targets/pnpu/mmproj-WePocketModel1.0-4B-Q8_0.pnpu            # API + Web page (default)

sh openai/start.sh   --model-file models/targets/pnpu/WePocketModel1.0-4B-Q4_0.pnpu   --mmproj-file models/targets/pnpu/mmproj-WePocketModel1.0-4B-Q8_0.pnpu --no-web   # API only
```

In a second terminal on the device, from the Demo root:

```bash
source .venv/bin/activate
pip install -r openai/requirements.txt
```

```python
import base64
from pathlib import Path
from openai import OpenAI

img_b64 = base64.b64encode(Path("samples/images/sample_frame.png").read_bytes()).decode("ascii")
client = OpenAI(base_url="http://localhost:7860/v1", api_key="local")
reply = client.chat.completions.create(
    model="wepocket-1.0-4b",
    messages=[
        {
            "role": "user",
            "content": [
                {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{img_b64}"}},
                {"type": "text", "text": "Describe what is happening in this image concisely."},
            ],
        }
    ],
    max_tokens=128,
)
print(reply.choices[0].message.content)
```

More in the [OpenAI API guide](openai/README.md): multimodal input, streaming, multi-turn conversations, and calls from other machines.

## Documentation

- [Model setup](docs/MODEL_SETUP.md): device requirements, targets, download and folder layout
- [Python API](sdk/PYTHON_API.md): every public class, method and parameter
- [Runtime API](sdk/RUNTIME_API.md): CPU affinity, performance mode and NPU device selection
- [C ABI](docs/C_ABI.md): native integration
- [Examples](examples/README.md): runnable Python examples
- [OpenAI API guide](openai/README.md): OpenAI-compatible HTTP server and Web UI
- [Decision Studio guide](demo/decision/README.md): interactive structured decision playground

## License

See [LICENSING.md](LICENSING.md), [NOTICE](NOTICE) and [LICENSES](LICENSES/).
