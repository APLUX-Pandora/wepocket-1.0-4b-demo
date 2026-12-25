#!/usr/bin/env python3
"""Fast single-token VLM generation (max_new_tokens=1) on the same model."""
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
                        {"type": "text", "text": "Is this an indoor scene? Answer with a single word: Yes or No."},
                    ],
                }],
                max_new_tokens=1,
                do_sample=False,
            )
            print("1-token reply:", repr(res.text))
            print("Stats:", res.statistics)
    finally:
        rt.close()


if __name__ == "__main__":
    main()
