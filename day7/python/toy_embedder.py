"""A toy embedder for lesson 12: no API key and no download. The same idea as ToyEmbedder.java."""
from __future__ import annotations

import hashlib
import math
import re

CONCEPTS = [
    {"rain", "raincoat", "monsoon", "wet", "drizzle", "waterproof", "dry", "poncho", "umbrella", "gumboot"},
    {"headphone", "headset", "earphone", "earbud", "neckband", "audio"},
    {"charger", "charge", "charging", "wireless", "power"},
    {"boot", "shoe", "sneaker", "sandal", "trail", "hiking", "muddy"},
    {"bottle", "flask", "cold", "insulated", "thermos"},
    {"lamp", "light", "led", "study", "desk"},
    {"fry", "fryer", "crispy", "oil", "cooking", "appliance"},
    {"bag", "backpack", "duffel", "pouch"},
]
_CONCEPT_OF = {w: i for i, group in enumerate(CONCEPTS) for w in group}


def _stem(word: str) -> str:
    return word[:-1] if len(word) > 3 and word.endswith("s") else word


class HashEmbedder:
    """A TOY 'model': words and character trigrams hashed into `dims` slots, plus a few hand-made synonym groups.
    Free and repeatable. Its quality says nothing about a real embedding model."""

    def __init__(self, dims: int = 64, model_key: str = "toyhash"):
        self.dims, self.model_key = dims, model_key

    def _slot(self, token: str) -> tuple[int, float]:
        digest = hashlib.md5(token.encode()).digest()
        return int.from_bytes(digest[:4], "big") % self.dims, 1.0 if digest[4] % 2 == 0 else -1.0

    def _one(self, text: str) -> list[float]:
        vec = [0.0] * self.dims
        for word in re.findall(r"[a-z0-9]+", text.lower()):
            word = _stem(word)
            if word in _CONCEPT_OF:
                slot, sign = self._slot(f"concept{_CONCEPT_OF[word]}")
                vec[slot] += 2.0 * sign
            slot, sign = self._slot(word)
            vec[slot] += sign
            padded = f"^{word}$"
            for i in range(len(padded) - 2):
                slot, sign = self._slot(padded[i:i + 3])
                vec[slot] += 0.3 * sign
        norm = math.sqrt(sum(x * x for x in vec)) or 1.0
        return [x / norm for x in vec]

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._one(t) for t in texts]


def compose_text(product: dict, max_chars: int = 1000) -> str:
    """What gets embedded: the words that describe the product. Price and rating say nothing about meaning."""
    parts = [product.get(k, "") for k in ("name", "brand", "category", "description")]
    return ". ".join(p for p in parts if p)[:max_chars]
