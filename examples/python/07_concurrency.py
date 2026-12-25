#!/usr/bin/env python3
"""Multi-concurrency (max_concurrency=2) example with WePocketModel1.0-4B on PNPU."""
import argparse
from concurrent.futures import ThreadPoolExecutor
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
            args.model_dir,
            model_file=args.model_file,
            mmproj_file=args.mmproj_file,
            context_length=2048,
            max_concurrency=2,
            runtime=rt,
        ) as model:
            prompts = [
                "Name three fruits in one short sentence.",
                "Name three planets in one short sentence.",
            ]
            with ThreadPoolExecutor(max_workers=2) as pool:
                futs = [
                    pool.submit(model.generate, [{"role": "user", "content": p}], max_new_tokens=32)
                    for p in prompts
                ]
                for i, f in enumerate(futs):
                    r = f.result()
                    print(f"[req {i}] {r.text} | stats={r.statistics}")
    finally:
        rt.close()


if __name__ == "__main__":
    main()
