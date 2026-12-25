# WePocketModel1.0-4B SDK

Loads encrypted WePocketModel1.0-4B `.pnpu` packages on Qualcomm Hexagon NPUs for multimodal text, image, and video generation and native Decision (JEV) scoring.

## What's included

| Path | Content |
| --- | --- |
| `pandora_wepocket_4b/` | Python package (`from pandora_wepocket_4b import LanguageModel`) |
| `include/` | C header |
| `lib/` | Prebuilt native library with its QNN runtime |
| `SHA256SUMS` | Checksums of the shipped files |

`lib/` contains `libwepocket_4b.so`, the Hexagon DSP skeletons under `lib/pnpu/`, and the dynamically loaded LGPL FFmpeg libraries under `lib/ffmpeg/`.

## Install

In your application's activated Python 3.10–3.12 environment, from the Demo root:

```bash
python -m pip install sdk/wheels/pandora_runtime-*.whl
python -m pip install ./sdk
```

The device must pass `sudo lms check`. The SDK does not install LMS or drivers and does not download models; see [Get the model](../README.md#2-get-the-model).

## Usage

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

## Documentation

- [Python API](PYTHON_API.md)
- [Runtime API](RUNTIME_API.md)
- [C ABI](../docs/C_ABI.md)
- [Examples](../examples/README.md)
- [Licensing](../LICENSING.md)
