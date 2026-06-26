"""Test OpenRouter chat with current .env settings."""
import os
import sys
from pathlib import Path

# Point to project root so imports and .env work
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

from dotenv import load_dotenv

load_dotenv(ROOT / ".env", override=True)

import httpx

# Read OpenRouter settings from .env
model = os.getenv("OPENROUTER_MODEL", "")
api_key = os.getenv("OPENROUTER_API_KEY", "")
base_url = os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")

print("Model from .env:", model)
print("API key configured:", bool(api_key))

# Ask the model for a small JSON reply
payload = {
    "model": model,
    "messages": [{"role": "user", "content": 'Return JSON: {"status": "ok"}'}],
    "temperature": 0.2,
    "response_format": {"type": "json_object"},
}
headers = {
    "Authorization": f"Bearer {api_key}",
    "Content-Type": "application/json",
}

with httpx.Client(timeout=90) as client:
    response = client.post(f"{base_url}/chat/completions", headers=headers, json=payload)
    print("HTTP status:", response.status_code)
    print("Body:", response.text[:800])
