"""Multi-turn conversation example using the OpenAI Python client."""
from __future__ import annotations

import os
from openai import OpenAI

base_url = os.environ.get("OPENAI_BASE_URL", "http://localhost:7860/v1")
api_key = os.environ.get("OPENAI_API_KEY", "local")
client = OpenAI(base_url=base_url, api_key=api_key)

messages = [
    {"role": "user", "content": "Remember this code word: ALBATROSS. Reply with OK."},
]
r1 = client.chat.completions.create(
    model="wepocket-1.0-4b",
    messages=messages,
    max_tokens=32,
)
reply1 = r1.choices[0].message.content or ""
print("Turn 1:", reply1)

messages.append({"role": "assistant", "content": reply1})
messages.append({"role": "user", "content": "What was the code word I asked you to remember?"})
r2 = client.chat.completions.create(
    model="wepocket-1.0-4b",
    messages=messages,
    max_tokens=32,
)
print("Turn 2:", r2.choices[0].message.content or "")
