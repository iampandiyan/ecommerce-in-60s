"""A toy embedder: no API key, no download, same answer every run.

It turns a text into a vector of 64 numbers. Words that sit in the same hand-made group below
(for example "jogging" and "running") push the vector in the same direction, so they end up close.
A real embedding model learns this from huge amounts of text; this toy only has the groups written here.
Its quality says nothing about a real model. It is here so you can see the plumbing without any setup.
"""
from __future__ import annotations

import hashlib
import math
import re

CONCEPTS = [
    {"run", "running", "runner", "jog", "jogging", "jogger", "sneaker", "trainer", "shoe", "cushion", "cushioning", "training"},
    {"rain", "raincoat", "monsoon", "wet", "drizzle", "waterproof", "poncho", "umbrella", "gumboot", "downpour"},
    {"headphone", "headset", "earphone", "earbud", "neckband", "audio"},
    {"charger", "charge", "charging", "battery", "power", "bank"},
    {"bottle", "flask", "cold", "insulated"},
    {"lamp", "light", "led", "desk", "study"},
    {"bag", "backpack", "duffel", "suitcase"},
]
_CONCEPT_OF = {word: i for i, group in enumerate(CONCEPTS) for word in group}


def _stem(word: str) -> str:
    return word[:-1] if len(word) > 3 and word.endswith("s") else word


class ToyEmbedder:
    def __init__(self, dims: int = 64, model_key: str = "toyhash"):
        self.dims = dims
        self.model_key = model_key

    def _slot(self, token: str) -> tuple[int, float]:
        digest = hashlib.md5(token.encode()).digest()
        return int.from_bytes(digest[:4], "big") % self.dims, 1.0 if digest[4] % 2 == 0 else -1.0

    def _one(self, text: str) -> list[float]:
        vec = [0.0] * self.dims
        for word in re.findall(r"[a-z0-9]+", text.lower()):
            word = _stem(word)
            if word in _CONCEPT_OF:                       # shared group: the "meaning" part
                slot, sign = self._slot(f"concept{_CONCEPT_OF[word]}")
                vec[slot] += 2.0 * sign
            slot, sign = self._slot(word)                 # the word itself
            vec[slot] += sign
            padded = f"^{word}$"                          # letter triples: a little help for model numbers
            for i in range(len(padded) - 2):
                slot, sign = self._slot(padded[i:i + 3])
                vec[slot] += 0.3 * sign
        norm = math.sqrt(sum(x * x for x in vec)) or 1.0
        return [x / norm for x in vec]

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._one(t) for t in texts]


def compose_text(product: dict, max_chars: int = 1000) -> str:
    """What gets embedded: the words that describe the product. Price says nothing about meaning."""
    parts = [product.get(k, "") for k in ("name", "brand", "category", "description")]
    return ". ".join(p for p in parts if p)[:max_chars]
