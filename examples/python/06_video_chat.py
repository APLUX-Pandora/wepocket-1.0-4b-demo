#!/usr/bin/env python3
"""Video understanding via pandora-video frame sampling + PNPU VLM."""
import argparse
from pandora_wepocket_4b import LanguageModel, PnpuOptions, Runtime


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model-dir", default="models")
    ap.add_argument("--model-file", default=None)
    ap.add_argument("--mmproj-file", default=None)
    ap.add_argument("--video", default="samples/videos/home_security_nvr.mp4")
    ap.add_argument("--device-id", default="0")
    args = ap.parse_args()

    dev = [int(x) for x in args.device_id.split(",")]
    rt = Runtime(pnpu=PnpuOptions(device_id=dev[0] if len(dev) == 1 else dev))
    try:
        with LanguageModel.from_pretrained(
            args.model_dir, model_file=args.model_file, mmproj_file=args.mmproj_file, runtime=rt
        ) as model:
            info = model.inspect_video(args.video)
            print("Video info:", info)

            res = model.generate(
                [{
                    "role": "user",
                    "content": [
                        {"type": "video", "video": args.video},
                        {"type": "text", "text": "Describe the main activity in this video concisely."},
                    ],
                }],
                video_options={"sampling": "uniform", "max_frames": 6},
                max_new_tokens=96,
            )
            print("Reply:", res.text)
            print("Usage:", res.usage)
            print("Stats:", res.statistics)
    finally:
        rt.close()


if __name__ == "__main__":
    main()
