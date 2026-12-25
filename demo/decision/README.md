# Decision Studio Web Demo

Interactive structured Decision (JEV) playground backed directly by `pandora_wepocket_4b.LanguageModel.decide()`.

```bash
bash demo/decision/run.sh \
  --model-dir models \
  --port 8765
```

On dual-NPU QCS9075 devices, you can optionally pass `--device-id 0,1` to enable dual-NPU inference.

Open `http://<device-ip>:8765/` in your browser to test scene classification (`choice`), presence checks (`noul`), ordered level scoring (`score` / `rank`), and custom image uploads.
