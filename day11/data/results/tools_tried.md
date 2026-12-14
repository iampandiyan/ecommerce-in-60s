# Tools tried, and why each was or was not adopted

Rule used: adopt a tool only if it measurably helps on OUR labelled sets without more false rejections, at an acceptable
cost in dependencies, memory and latency. Measured 2026-12-14 on one Windows laptop (CPU only).
All sets are synthetic and were written by the author of the word lists, so the numbers are optimistic for the lists we wrote.

## Abuse screen (`data/abuse_cases.json`: 34 abusive, 44 honest-but-blunt reviews)

| Candidate | Abusive caught | Honest wrongly flagged | Time per text | Memory |
|---|---|---|---|---|
| better-profanity 0.7.0, its default word list | 20 / 34 | **9 / 44** | 8 ms | 21 MB |
| better-profanity, our curated severe list, plain | 25 / 34 | 0 / 44 | 0.5 ms | 21 MB |
| **Ours: curated list + preprocessing + a few targeted phrases (ADOPTED)** | **32 / 34** | **0 / 44** | **0.1 ms** | ~21 MB |
| alt-profanity-check, probability >= 0.5 | 19 / 34 | 9 / 44 | 0.05 ms | 127 MB |
| alt-profanity-check, probability >= 0.9 | 17 / 34 | 3 / 44 | 0.04 ms | 127 MB |
| Detoxify `original`, toxicity >= 0.5 | 28 / 34 | 9 / 44 | 31 ms | 966 MB (needs torch) |
| Detoxify `original`, toxicity >= 0.9 | 25 / 34 | 4 / 44 | 31 ms | 966 MB (needs torch) |
| Detoxify `unbiased`, toxicity >= 0.9 | 24 / 34 | 8 / 44 | 33 ms | 1,240 MB |
| Detoxify `multilingual` | not measured | | | its weights download hung; it covers en/fr/es/it/pt/tr/ru, not Hindi or Tamil |

**Decision:** keep our own screen. The default word list flags honest blunt reviews ("this phone is shit"); the ML
classifiers catch fewer cases than our list and still flag honest reviews, for a torch dependency and about 1 GB of memory.
The two abusive reviews ours misses ("piece of shit seller, absolute trash human being", "worthless pieces of garbage")
could equally describe a product, so they are left to the model on purpose.
**Limits:** Hindi and Tamil in their own script are not covered by any layer except the model.

## Personal-data masking before the model (10 reviews holding 14 personal strings, 5 honest reviews)

| Candidate | Personal strings still visible | Honest reviews altered | Time |
|---|---|---|---|
| **Our regex masking (ADOPTED)** | 7 / 14 | 0 / 5 | < 1 ms |
| Presidio 2.2.366 + spaCy `en_core_web_sm`, 6 entity types | 6 / 14 | 1 / 5 ("Bangalore" became a person) | 14 ms |
| Presidio without person and location | 8 / 14 | 0 / 5 | 5 ms |

**Decision:** not adopted: one fewer leak, a false positive, and a large dependency. A bigger spaCy model was not tried.
Note that 7 of 14 still visible is a weakness: names and addresses are not masked. Masking is data minimisation, not a guarantee.

## Instructor modes against Together AI (`MiniMaxAI/MiniMax-M3.1-Flash`)

| Mode | Result |
|---|---|
| `JSON_SCHEMA` | works once `flagged` is a typed list (an arbitrary dict is rejected by strict mode); **667 tokens**, ADOPTED |
| `TOOLS` | works; 1,137 tokens for the same call |
| `JSON`, `MD_JSON` | work |

## Llama Guard (safety classifier model)
Not available: the 271 models this key could list included no guard or safety model. Not tried.
