# Model setup

## Device requirements

- A compatible Linux device with Aidlux LMS (`sudo lms check` returns true), drivers, DSP firmware and BSP/FastRPC support.
- Python 3.10–3.12 in the Demo environment (see [Install](../README.md#1-install)).
- The SDK includes its QNN runtime libraries. Do not install QNN separately or set QNN paths.

## Targets

Pick the folder for your device's SoC:

| SoC | Target folder |
| --- | --- |
| QCS8550 | `pnpu` |
| QCS9075 | `pnpu` |
| QCS8625 | `pnpu` |
| QCS8275 | `pnpu` |

All four SoCs share the same universal encrypted `.pnpu` package under `targets/pnpu/`.

## Download

From the Demo root, in the activated environment, download the shared resources once and then one target:

```bash
hf download APLUX-Pandora/WePocketModel1.0-4B --local-dir models --exclude "targets/*" --exclude "media/*" --exclude README.md --exclude .gitattributes
hf download APLUX-Pandora/WePocketModel1.0-4B --local-dir models --include "targets/<target-folder>/*"
```

Run `hf auth login` first if the repository is private. Keep one target per model folder: to switch devices, move the old `targets/` folder out or download into a new folder.

## Folder layout

After the download, `models/` looks like this:

```text
models/
├── models.json
└── targets/
    └── pnpu/
        ├── WePocketModel1.0-4B-Q4_0.pnpu
        ├── WePocketModel1.0-4B-Q4_K_M.pnpu
        ├── mmproj-WePocketModel1.0-4B-Q8_0.pnpu
        ├── mmproj-WePocketModel1.0-4B-F16.pnpu
        ├── decision_slot.f32
        └── decision_head.f32
```

The SDK reads `models.json`, checks that the shared resources and one complete target are present, and reports what is missing. `hf download` verifies each large file's checksum.

All model weights in [APLUX-Pandora/WePocketModel1.0-4B](https://huggingface.co/APLUX-Pandora/WePocketModel1.0-4B) under `targets/pnpu/` are encrypted `.pnpu` packages bound to live Aidlux LMS authorization. Unencrypted model files are rejected at load time.

| Component | Variant | File | Size |
| --- | --- | --- | --- |
| Language model | `Q4_0` (default) | `targets/pnpu/WePocketModel1.0-4B-Q4_0.pnpu` | 2.37 GiB |
| Language model | `Q4_K_M` | `targets/pnpu/WePocketModel1.0-4B-Q4_K_M.pnpu` | 2.65 GiB |
| Vision projector | `Q8_0` (default) | `targets/pnpu/mmproj-WePocketModel1.0-4B-Q8_0.pnpu` | 350 MiB |
| Vision projector | `F16` | `targets/pnpu/mmproj-WePocketModel1.0-4B-F16.pnpu` | 642 MiB |
| Decision assets | `F32` | `targets/pnpu/decision_slot.f32`, `targets/pnpu/decision_head.f32` | 2.5 MiB |

Pass explicit paths via `model_file=` and `mmproj_file=` (or `--model-file` and `--mmproj-file` on the CLI). Decision assets (`decision_slot.f32` and `decision_head.f32`) are auto-discovered next to `model_file` when omitted.

## Troubleshooting

| Message or symptom | What to do |
| --- | --- |
| `AuthorizationError` / `sudo lms check` is not `true` | Activate Aidlux LMS on the device and confirm `sudo lms check` returns `true`. |
| Missing `.pnpu` file or target directory | Re-run the `hf download` command for `targets/pnpu/*` and verify with `SHA256SUMS`. |
| `UnsupportedFeatureError` on `device_id=[0, 1]` | Dual-NPU mode is only available on dual-NPU SoCs (QCS9075). Use `device_id=0` on single-NPU devices. |
| Port already in use (`7860` or `8765`) | Stop the running server or pass a different `--port`. |
