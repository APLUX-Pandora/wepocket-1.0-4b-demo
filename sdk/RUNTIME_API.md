# Runtime

`pandora_wepocket_4b` · Hardware settings for advanced use: CPU affinity, PNPU performance mode, and NPU device.

Most applications do not need this page. When you load a model without `runtime=`, or with `runtime=None`, the SDK applies the default settings below. Use a Runtime only to change those settings.

## Defaults

| Setting | Default |
| --- | --- |
| CPU affinity | `"default"`: the SDK's recommended CPUs for the detected SoC |
| Performance mode | `"burst"` |
| Priority | `"normal"` |
| NPU device | `0` |

The recommended CPUs are QCS8625: CPU 2, 3, 7 (`0x8c`); QCS8275: CPU 1, 2, 3 (`0x0e`); all other SoCs, including QCS8550 and QCS9075: CPU 5, 6, 7 (`0xe0`).

## Options

| Option | Values |
| --- | --- |
| `CpuOptions.affinity` | `"default"`, or a nonempty list of CPU IDs such as `[1, 2, 3]`. The CPUs must exist, be online and be allowed for the process. |
| `CpuOptions.audio_affinity` | Optional (`None` or `"default"` inherits `affinity`), or a nonempty list of CPU IDs for host audio preprocessing. |
| `CpuOptions.video_affinity` | Optional (`None` or `"default"` inherits `affinity`), or a nonempty list of CPU IDs for host video preprocessing. |
| `CpuOptions.vision_affinity` | Optional (`None` or `"default"` inherits `affinity`), or a nonempty list of CPU IDs for host vision/image preprocessing. |
| `QnnOptions.performance_mode` | One of the performance modes below. |
| `QnnOptions.priority` | `"low"`, `"normal"`, `"normal_high"` or `"high"`. |
| `QnnOptions.device_id` | An NPU device ID available on the target, for example `1` for the second NPU on QCS9075. |

Invalid types or values raise an error when the Runtime is created. Unsupported settings, missing CPUs and unavailable devices raise an error; the SDK never ignores, narrows or replaces a setting silently. Settings are fixed for the lifetime of a Runtime.

### PNPU options (`PnpuOptions`)

| Option | Values |
| --- | --- |
| `PnpuOptions.performance_mode` | One of the supported performance modes below (default `"burst"`). |
| `PnpuOptions.device_id` | Single NPU ID `int` (default `0`) or dual-NPU list `[0, 1]` on QCS9075. Requesting `1` or `[0, 1]` on a single-NPU SoC raises `UnsupportedFeatureError`. |

## Performance modes

| Mode | RPC polling |
| --- | --- |
| `"burst"`, `"sustained_high_performance"`, `"high_performance"` | On |
| `"balanced"`, `"low_balanced"` | Off |
| `"high_power_saver"`, `"power_saver"`, `"low_power_saver"`, `"extreme_power_saver"` | Off |
| `"system_settings"` | Off; the system manages performance |

The modes are listed from highest performance to lowest power. The SDK applies the RPC settings recommended by QNN for each mode; they are not user options.

## Supported by this SDK

| Option | Supported values |
| --- | --- |
| `CpuOptions.affinity`, `video_affinity` | All values above |
| `CpuOptions.audio_affinity`, `vision_affinity` | Not used by this SDK (no host audio/vision preprocessing affinity binding; omit or leave `"default"`) |
| `PnpuOptions.performance_mode` | `"burst"`, `"sustained_high_performance"`, `"high_performance"`, `"balanced"`, `"low_balanced"`, `"high_power_saver"`, `"power_saver"`, `"low_power_saver"`, `"extreme_power_saver"` (`"system_settings"` is not supported by PNPU and raises `UnsupportedFeatureError`) |
| `PnpuOptions.device_id` | `0` on QCS8550/QCS8625/QCS8275; `0`, `1`, or `[0, 1]` on QCS9075 (requesting `1` or `[0, 1]` on single-NPU SoCs raises `UnsupportedFeatureError`) |
| `QnnOptions` | Re-exported for contract compatibility; passing `Runtime(qnn=QnnOptions(...))` to `LanguageModel.from_pretrained()` raises `UnsupportedFeatureError` on this PNPU-only SDK (use `PnpuOptions`) |

## Usage

```python
from pandora_wepocket_4b import LanguageModel, Runtime, CpuOptions, PnpuOptions

with Runtime(
    cpu=CpuOptions(affinity=[5, 6, 7]),
    pnpu=PnpuOptions(performance_mode="burst", device_id=0),
) as runtime:
    with LanguageModel.from_pretrained(
        model_file="models/targets/pnpu/WePocketModel1.0-4B-Q4_0.pnpu",
        mmproj_file="models/targets/pnpu/mmproj-WePocketModel1.0-4B-Q8_0.pnpu",
        runtime=runtime,
    ) as model:
        res = model.generate([{"role": "user", "content": "Hello"}])
        print(res.text)
    print(runtime.status())
```

## Status

`runtime.status()` returns a read-only snapshot of the settings submitted to the backend:

| Field | Meaning |
| --- | --- |
| `soc_id` | Detected SoC ID, or `None` |
| `cpu_affinity` | Requested affinity |
| `cpu_mask` | Submitted CPU mask, such as `"0xe0"` |
| `audio_cpu_affinity`, `audio_cpu_mask` | Audio preprocessing affinity and resolved CPU mask (equals `cpu_mask` when `"default"`) |
| `video_cpu_affinity`, `video_cpu_mask` | Video preprocessing affinity and resolved CPU mask (equals `cpu_mask` when `"default"`) |
| `vision_cpu_affinity`, `vision_cpu_mask` | Vision/image preprocessing affinity and resolved CPU mask (equals `cpu_mask` when `"default"`) |
| `performance_mode`, `priority`, `device_id` | Submitted NPU settings |
| `rpc_control_latency_us`, `rpc_polling_time_us` | Submitted RPC settings |

## Lifecycle

Without `runtime=`, each model owns its default Runtime and releases it on close. A Runtime you create can be shared by several models of this SDK in one process; each model keeps a reference. Finish requests and close streams first, then close the models, then close the Runtime. Closing the Runtime early does not invalidate loaded models. `close()` is safe to call twice.

Run the NPU models of different Demos in separate processes.

C applications use the same settings through [pandora_runtime.h](include/pandora_runtime.h); see the [C ABI](../docs/C_ABI.md).
