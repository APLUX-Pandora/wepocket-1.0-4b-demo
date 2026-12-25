#!/usr/bin/env python3
"""Native WePocketModel1.0 Decision (JEV) inference (choice & noul) on the same model."""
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
            # 1) Multi-choice Decision (choice)
            r_choice = model.decide(
                candidates=[
                    "An indoor office or room scene",
                    "An outdoor highway with cars",
                    "A beach with ocean waves",
                    "A snowy mountain peak",
                ],
                decision_type="choice",
                context="Classify the main scene shown in the image.",
                instructions="Select the best matching scene description.",
                image=args.image,
            )
            print(f"[choice] pred={r_choice.pred} ({r_choice.description}) conf={r_choice.confidence:.4f}")
            for c in r_choice.candidates:
                print(f"  [{c.index}] prob={c.probability:.4f} logit={c.logit:+.3f} | {c.description}")
            print("  timings_ms:", r_choice.timings_ms)

            # 2) Binary Yes/No Decision (noul)
            r_noul = model.decide(
                decision_type="noul",
                context="Is there a person visible in the image?",
                instructions="Is there a person visible in the image?",
                image=args.image,
            )
            print(f"[noul] pred={r_noul.pred} ({r_noul.description}) conf={r_noul.confidence:.4f}")
            print("  timings_ms:", r_noul.timings_ms)
    finally:
        rt.close()


if __name__ == "__main__":
    main()
