"""Compare keyword rules alone with rules plus the model, on unseen wording.

Usage: set INTAKE_LLM=ollama (and optionally OLLAMA_MODEL), then run this file.
"""
import json
import os
import sys
import time
from pathlib import Path

from intake import llm, rules

PHRASES = json.loads((Path(__file__).parent / "tests" / (sys.argv[1] if len(sys.argv) > 1 else "phrases.json")).read_text(encoding="utf-8"))
# A wrong one of these sends a patient to Emergency.
URGENT = {"heart_attack", "stroke_signs", "self_harm", "unconscious", "heavy_bleeding", "vision_loss"}


def score(found):
    wanted = sum(len(p["expect"]) for p in PHRASES)
    hit = sum(len(set(p["expect"]) & f) for p, f in zip(PHRASES, found))
    extra = [(p["text"], sorted(f - set(p["expect"]))) for p, f in zip(PHRASES, found) if f - set(p["expect"])]
    return hit, wanted, extra


def report(title, found):
    hit, wanted, extra = score(found)
    false_urgent = sum(bool(URGENT & set(codes)) for _, codes in extra)
    print(f"{title}: found {hit}/{wanted} symptoms, wrong additions in {len(extra)}/{len(PHRASES)} "
          f"phrases ({false_urgent} would falsely raise an emergency)")
    for phrase, f in zip(PHRASES, found):
        missed, added = sorted(set(phrase["expect"]) - f), sorted(f - set(phrase["expect"]))
        if missed or added:
            print(f"    {phrase['text']!r} missed={missed} added={added}")


if __name__ == "__main__":
    keyword = [rules.detect(p["text"]) for p in PHRASES]
    report("Rules only", keyword)
    if llm.provider():
        model = llm.model_name() if llm.provider() == "ollama" else llm.provider()
        start = time.time()
        combined = [k | llm.extract(p["text"]) for k, p in zip(keyword, PHRASES)]
        report(f"Rules + {model}", combined)
        print(f"Average {(time.time() - start) / len(PHRASES):.1f}s per description")
