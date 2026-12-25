#!/usr/bin/env python3
"""Multimodal image+text VLM generation with WePocketModel1.0-4B on PNPU."""
import argparse
from pandora_wepocket_4b import LanguageModel, PnpuOptions, Runtime


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model-dir", default="models")
    ap.add_argument("--model-file", default=None)
    ap.add_argument("--mmproj-file", default=None)
    ap.add_argument("--image", default="samples/images/sample_frame.png")
    ap.add_argument("--device-id", default="0")
    args = ap.parse_args()

    dev = [int(x) for x in args.device_id.split(",")]
    rt = Runtime(pnpu=PnpuOptions(device_id=dev[0] if len(dev) == 1 else dev))
    try:
        with LanguageModel.from_pretrained(
            args.model_dir, model_file=args.model_file, mmproj_file=args.mmproj_file, runtime=rt
        ) as model:
            res = model.generate(
                [{
                    "role": "user",
                    "content": [
                        {"type": "image", "image": args.image},
                        {"type": "text", "text": "Describe what is happening in this image concisely."},
                    ],
                }],
                max_new_tokens=64,
            )
            print("Reply:", res.text)
            print("Usage:", res.usage)
            print("Stats:", res.statistics)
    finally:
        rt.close()


if __name__ == "__main__":
    main()
