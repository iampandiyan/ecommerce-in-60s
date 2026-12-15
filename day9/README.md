# How I chose an embedding model: nine models, three rules

Video: [Day 9 on LinkedIn](https://lnkd.in/p/gW3rtwkX)

The model with the best score is not the one I chose.

My shop needs an embedding model to search by meaning. A wrong choice means slow search, poor results or a big bill. So I compared nine models through one API (OpenRouter), changing only the settings.

This folder has **results and test queries, no code**. You cannot re-run my test from here (the evaluation code and the product catalogue are not included). You can reuse the method.

![Nine models checked against three rules](models-vs-rules.png)

## The test

- **58 hand-written test searches** ([golden.json](golden.json)) in five groups: exact words, the same thing in other words, what the buyer wants to do, Hindi/Tamil/Spanish, and nonsense.
- Each search lists the **product types** that count as right (`relevant`) or acceptable (`related`).
- The score is **nDCG@10**: 1.00 means the best results are all at the top. Nonsense searches are counted separately, so 54 searches are scored.
- Search is **hybrid**: keyword score (BM25) plus vector score in one Elasticsearch query.

## Three rules, then quality

1. **Speed:** the buyer is waiting. Median answer 1.2 s or less, and 95th percentile 1.5 s or less.
2. **Languages:** at least 0.80 on the Hindi, Tamil and Spanish searches.
3. **Cost:** 1 dollar or less to embed all 100,024 products.

Only models that pass all three are ranked by quality. Fail one and the model is out. I set these limits before ranking the models. They are my own judgement calls, made after seeing earlier measurements.

## How each number is calculated

| Number | Calculation |
|---|---|
| Quality (nDCG@10) | Look at the top 10 results of a search. A right product type earns 3 points, a close one 1, a wrong one 0. Each is divided by log2(position + 1), so lower positions earn less. The total is divided by the score of a perfect list (10 right results). Average over 54 searches. Nonsense searches are left out, and only checked for whether anything came back |
| Languages | The same score, on the 6 Hindi, Tamil and Spanish searches (4 Hindi, 1 Tamil, 1 Spanish) |
| Speed | The time of the embedding call for a search text, repeated. Six models: 20 calls on one reused connection. Gemini, Titan and Qwen 4B: 15 calls on a new connection each time. Median and 95th percentile |
| Cost | 64 real product texts sent in two batches of 32. The billed cost, divided by 64, times 100,024 products |

The 58 searches were run as two groups, 38 for tuning and 20 held out (every third search). "All 54" combines both.

## Results

| Model | Speed (median) | Languages | Cost, 100k products | Quality (54 searches) | Passed? |
|---|---|---|---|---|---|
| `qwen/qwen3-embedding-8b` | 2.9 s | 1.00 | $0.16 | 0.97 | No: speed |
| `qwen/qwen3-embedding-4b` | 15.6 s * | 1.00 | $0.33 | 0.97 | No: speed |
| `google/gemini-embedding-001` | 3.0 s * | 0.99 | $2.38 | 0.97 | No: speed, cost |
| `intfloat/multilingual-e5-large` | 1.7 s | 1.00 | $0.17 | 0.96 | No: speed |
| **`baai/bge-m3`** | **0.91 s** | **0.91** | **$0.17** | **0.95** | **Yes, chosen** |
| `perplexity/pplx-embed-v1-0.6b` | 0.84 s | 0.83 | $0.06 | 0.94 | Yes |
| `amazon/titan-embed-text-v2` | 2.0 s * | 0.65 | $0.31 | 0.91 | No: speed, languages |
| `voyageai/voyage-4-lite` | 0.81 s | 0.68 | $0.32 | 0.91 | No: languages |
| `openai/text-embedding-3-small` | 1.1 s | 0.37 | $0.30 | 0.90 | No: languages |

\* Timed only on a new connection for each call, which is slower than a reused one.

**Why BGE-M3 over Perplexity:** the quality is almost the same (0.95 and 0.94). BGE-M3 was better on Hindi, Tamil and Spanish. For an English-only shop, Perplexity would be the better pick.

## On the live shop

After the switch, on the full catalogue of 100,024 products (30 October 2026), using the 20 searches never used for tuning:

| | Keywords only | BGE-M3 hybrid |
|---|---|---|
| nDCG@10 | 0.44 | 0.94 |

Embedding the whole catalogue cost about 17 cents.

## Honest limits

These results describe this shop's data and my rules. They do not say one model is better than another in general.

- A small test: 54 scored searches, only 6 of them in Hindi, Tamil or Spanish.
- The products are synthetic.
- One run per model. Differences of about 0.02 are noise.
- Speed was measured from my laptop, not the server.
- With a speed limit of 1 second at the 95th percentile, Perplexity would have won.
- Nonsense searches still return something on the full catalogue. I have not fixed that.
- Prices and speeds change. These are from late October 2026.

## Raw results

| File | What it holds |
|---|---|
| `results/or<model>.log` | The score tables for one model. `TUNE` is 38 searches, `HOLDOUT` is 20; `sim>=` is the similarity cut-off |
| `results/orvoyage4lite_backfill.log` | The embedding run for Voyage, which was done separately from its scoring |
| `results/latency.json` | Speed on a reused connection, in milliseconds, for six of the models |

The "all 54 searches" figure above combines the two halves at no cut-off (`sim>=0.00`): 36 scored tune searches and 18 scored held-out searches.

## Try it on your own data

1. Write 30 to 60 searches that your users would really type, and mark the right answers.
2. Keep every third search aside and never tune on it.
3. Write your rules (speed, languages, cost) before you rank.
4. Embed the same texts with each model and score every model the same way.
5. Check the winner again on your full data.

Related: [Day 8, semantic search demo](../day8/)
