# Examples

## Overview

| Example | What it shows |
| --- | --- |
| [python/01_text_chat.py](python/01_text_chat.py) | Basic text-only generation |
| [python/02_image_chat.py](python/02_image_chat.py) | Multimodal image + text VLM generation |
| [python/03_generate_one_token.py](python/03_generate_one_token.py) | Fast single-token generation (`max_new_tokens=1`) |
| [python/04_decision_jev.py](python/04_decision_jev.py) | Native Decision (JEV) inference (`choice` and `noul`) skipping 248K `lm_head` |
| [python/05_multi_turn.py](python/05_multi_turn.py) | Multi-turn conversation with `DynamicCache` and `query()` |
| [python/06_video_chat.py](python/06_video_chat.py) | Video understanding via `pandora-video` frame sampling |
| [python/07_concurrency.py](python/07_concurrency.py) | Multi-concurrency (`max_concurrency=2`) inference |

## Before you run

Complete [Install](../README.md#1-install) and [Get the model](../README.md#2-get-the-model). Run every command from the Demo root in the activated environment. Stop the Web Demo first; examples and the Web Demo share the NPU.

## Python examples

### 01_text_chat.py

Basic text-only generation.

```bash
python examples/python/01_text_chat.py
```

Output:

```text
Reply: An NPU (Neural Processing Unit) is a specialized hardware accelerator designed to efficiently execute deep learning and artificial intelligence tasks by optimizing the processing of neural network operations.
```

### 02_image_chat.py

Multimodal image + text generation on `samples/images/sample_frame.png`.

```bash
python examples/python/02_image_chat.py
```

Output:

```text
Reply: This image captures a serene and minimalist home office, bathed in the soft glow of natural light streaming through a large window.
Usage: {'completion_tokens': 48, 'image_tokens': 880, 'prompt_tokens': 902, 'total_tokens': 950}
```

### 03_generate_one_token.py

Low-latency single-token generation (`max_new_tokens=1`).

```bash
python examples/python/03_generate_one_token.py
```

Output:

```text
1-token reply: 'No'
```

### 04_decision_jev.py

Native Decision (JEV) `choice` and `noul` scoring on the loaded model without running the 248K `lm_head`.

```bash
python examples/python/04_decision_jev.py
```

Output:

```text
[choice] pred=0 (An indoor office or room scene) conf=0.9740
  [0] prob=0.9740 logit=+3.253 | An indoor office or room scene
  [1] prob=0.0159 logit=-0.860 | An outdoor highway with cars
  [2] prob=0.0059 logit=-1.847 | A beach with ocean waves
  [3] prob=0.0041 logit=-2.207 | A snowy mountain peak
[noul] pred=1 (Yes / true) conf=0.9965
```

### 05_multi_turn.py

Multi-turn conversation using `DynamicCache` and `query()`.

```bash
python examples/python/05_multi_turn.py
```

Output:

```text
Turn 1: Got it! Your favorite fruit is **mango**. 🥭 I'll keep that in mind for our future conversations. Is there anything specific about mangoes
Turn 2: Your favorite fruit is **mango**. 🥭
Cache: {'context_length': 4096, 'remaining_tokens': 4018, 'turn_tokens': [51, 27], 'turns': 4, 'used_tokens': 78}
```

### 06_video_chat.py

MP4/MOV video understanding on `samples/videos/home_security_nvr.mp4`.

```bash
python examples/python/06_video_chat.py
```

Output:

```text
Video info: {'codec': 'h264', 'duration_s': 6.0, 'format': 'mp4', 'fps': 25.0, 'frame_count': 150, 'has_audio': False, 'height': 720, 'path': 'samples/videos/home_security_nvr.mp4', 'size_bytes': 125504, 'width': 1280}
Reply: The video shows a room with a desk and a chair.
Usage: {'completion_tokens': 12, 'image_tokens': 1440, 'prompt_tokens': 1467, 'total_tokens': 1479}
```

### 07_concurrency.py

Concurrent multi-slot generation with `max_concurrency=2`.

```bash
python examples/python/07_concurrency.py
```

Output:

```text
[req 0] Apples, bananas, and oranges are three common fruits.
[req 1] The three planets are Mercury, Venus, and Earth.
```
