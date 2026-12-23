"""Write briefs for the made-up patients with the local model, for the hosted demo.

Run after changing the patients, the guideline text or the instructions.
"""
import json

from intake import brief, demo


def main():
    saved = {}
    for session in demo.patients():
        # "" leaves out private history, as the hosted demo does.
        details, query, pages = brief.describe(session, "")
        passages = brief.INDEX.search(query, pages=pages)
        if not passages:
            continue
        prompt = brief.full_prompt(details, passages)
        points = brief.grounded(brief.ask_ollama(prompt), passages)
        saved[brief.saved_key(prompt)] = points
        print(f"\n{session.complaint}: {len(points)} points")
        for point in points:
            print(f"  - {point['point']}  [{point['passage']}]")
    brief.SAVED_FILE.write_text(json.dumps(saved, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
