"""Gemini REST provider. The key stays on the server and is sent only as a header."""
import os
import httpx
from fastapi import HTTPException

class Gemini:
    def __init__(self, key: str, model: str, embed_model: str, client: httpx.Client | None = None):
        self.model, self.embed_model = model, embed_model
        self.client = client or httpx.Client(timeout=30)
        self.headers = {"x-goog-api-key": key}

    def _post(self, model: str, method: str, body: dict) -> dict:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:{method}"
        res = self.client.post(url, json=body, headers=self.headers)
        res.raise_for_status()
        return res.json()

    def embed(self, texts: list[str]) -> list[list[float]]:
        out = []
        for i in range(0, len(texts), 100):
            reqs = [{"model": f"models/{self.embed_model}", "content": {"parts": [{"text": t}]}}
                    for t in texts[i:i + 100]]
            out += [e["values"] for e in self._post(self.embed_model, "batchEmbedContents", {"requests": reqs})["embeddings"]]
        return out

    def generate(self, system: str, prompt: str) -> str:
        data = self._post(self.model, "generateContent", {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json"}})
        return "".join(p.get("text", "") for p in data["candidates"][0]["content"]["parts"])

def get_provider() -> Gemini:
    key, model = os.getenv("GEMINI_API_KEY"), os.getenv("GEMINI_MODEL")
    if not key or not model:
        raise HTTPException(503, "Answers are not configured: set GEMINI_API_KEY and GEMINI_MODEL")
    return Gemini(key, model, os.getenv("GEMINI_EMBED_MODEL", "gemini-embedding-001"))
