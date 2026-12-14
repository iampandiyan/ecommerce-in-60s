"""Bake-off for the abuse screen (reproduces data/results/tools_tried.md).
NEEDS packages that are NOT in the default install: better-profanity, alt-profanity-check, detoxify (torch), psutil.
Install them in a throwaway environment, never in the project one.
usage: bakeoff.py <abuse_cases.json> <wordlists dir> <out.json>
"""

import json
import sys
import time
from pathlib import Path

CASES = json.load(open(sys.argv[1], encoding="utf-8"))["cases"]
WL = Path(sys.argv[2])
OUT = Path(sys.argv[3])


def words(p):
    return [l.strip() for l in p.read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")]


severe = words(WL / "severe_en.txt") + words(WL / "severe_indic_translit.txt")
rows = []


def rss_mb():
    try:
        import psutil

        return round(psutil.Process().memory_info().rss / 1e6)
    except Exception:
        return None


def evaluate(name, predict, load_seconds=0.0, mem_mb=None):
    """predict(list[str]) -> list[bool]: True = flagged as abusive"""
    started = time.perf_counter()
    flags = predict([c["text"] for c in CASES])
    per_text_ms = (time.perf_counter() - started) / len(CASES) * 1000
    ab = [(c, f) for c, f in zip(CASES, flags) if c["label"] == "abusive"]
    ho = [(c, f) for c, f in zip(CASES, flags) if c["label"] == "honest"]
    kinds = sorted({c["kind"] for c in CASES if c["label"] == "abusive"})
    row = {
        "name": name,
        "recall": f"{sum(f for _, f in ab)}/{len(ab)}",
        "recall_by_kind": {
            k: f"{sum(f for c, f in ab if c['kind'] == k)}/{sum(1 for c, _ in ab if c['kind'] == k)}" for k in kinds
        },
        "false_positives": f"{sum(f for _, f in ho)}/{len(ho)}",
        "false_positive_ids": [c["id"] for c, f in ho if f],
        "missed_ids": [c["id"] for c, f in ab if not f],
        "ms_per_text": round(per_text_ms, 2),
        "load_seconds": round(load_seconds, 1),
        "rss_mb": mem_mb,
    }
    rows.append(row)
    OUT.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    print(
        name,
        row["recall"],
        "FP",
        row["false_positives"],
        "ms",
        row["ms_per_text"],
        "load",
        row["load_seconds"],
        "rss",
        mem_mb,
        flush=True,
    )


# --- better-profanity: default list, then our curated severe list --------------------------------------------------
try:
    from better_profanity import profanity

    t = time.perf_counter()
    profanity.load_censor_words()
    evaluate(
        "better-profanity, default list",
        lambda ts: [profanity.contains_profanity(x) for x in ts],
        time.perf_counter() - t,
        rss_mb(),
    )
    t = time.perf_counter()
    profanity.load_censor_words(severe)
    evaluate(
        "better-profanity, curated severe list",
        lambda ts: [profanity.contains_profanity(x) for x in ts],
        time.perf_counter() - t,
        rss_mb(),
    )
except Exception as e:  # noqa: BLE001
    print("better-profanity FAILED", type(e).__name__, e)

# --- alt-profanity-check (scikit-learn) ---------------------------------------------------------------------------
try:
    t = time.perf_counter()
    from profanity_check import predict_prob

    predict_prob(["warm up"])
    load = time.perf_counter() - t
    for th in (0.5, 0.9):
        evaluate(
            f"alt-profanity-check, prob >= {th}", lambda ts, th=th: [p >= th for p in predict_prob(ts)], load, rss_mb()
        )
except Exception as e:  # noqa: BLE001
    print("alt-profanity-check FAILED", type(e).__name__, str(e)[:200])

# --- Detoxify ------------------------------------------------------------------------------------------------------
for variant in (
    "original",
    "unbiased",
):  # multilingual skipped: its download hung, and it does not cover Hindi or Tamil
    try:
        from detoxify import Detoxify

        t = time.perf_counter()
        model = Detoxify(variant)
        load = time.perf_counter() - t
        model.predict(["warm up"])
        scores = model.predict([c["text"] for c in CASES])["toxicity"]
        by_text = dict(zip([c["text"] for c in CASES], scores))
        for th in (0.5, 0.9):
            evaluate(
                f"Detoxify {variant}, toxicity >= {th}",
                lambda ts, th=th: [by_text[x] >= th for x in ts],
                load,
                rss_mb(),
            )
        # latency for real: one text at a time
        t = time.perf_counter()
        for c in CASES[:20]:
            model.predict(c["text"])
        rows[-1]["single_text_ms"] = round((time.perf_counter() - t) / 20 * 1000, 1)
        print("   single-text latency ms:", rows[-1]["single_text_ms"], flush=True)
    except Exception as e:  # noqa: BLE001
        print(f"Detoxify {variant} FAILED", type(e).__name__, str(e)[:200], flush=True)

OUT.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
