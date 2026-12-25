#!/usr/bin/env python3
"""Multi-turn conversation using DynamicCache."""
import argparse
from pandora_wepocket_4b import LanguageModel, PnpuOptions, Runtime


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model-dir", default="models")
    ap.add_argument("--model-file", default=None)
    ap.add_argument("--mmproj-file", default=None)
    ap.add_argument("--device-id", default="0")
    args = ap.parse_args()

    dev = [int(x) for x in args.device_id.split(",")]
    rt = Runtime(pnpu=PnpuOptions(device_id=dev[0] if len(dev) == 1 else dev))
    try:
        with LanguageModel.from_pretrained(
            args.model_dir, model_file=args.model_file, mmproj_file=args.mmproj_file, runtime=rt
        ) as model:
            with model.new_cache() as cache:
                msgs = [{"role": "user", "content": "My favorite fruit is mango. Remember it."}]
                r1 = model.generate(msgs, cache=cache, max_new_tokens=32)
                print("Turn 1:", r1.text)
                msgs.append({"role": "assistant", "content": r1.text})
                msgs.append({"role": "user", "content": "What is my favorite fruit?"})
                r2 = model.generate(msgs, cache=cache, max_new_tokens=32)
                print("Turn 2:", r2.text)
                print("Cache:", cache.query())
    finally:
        rt.close()


if __name__ == "__main__":
    main()
